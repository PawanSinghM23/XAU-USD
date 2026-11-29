"""FastAPI backend for trading dashboard.

F-03: every endpoint except /api/health requires localhost + bearer
token. Every state-changing call routes through trading_controller.
"""

import asyncio
import hmac
import json
import math
from pathlib import Path
import re
from fastapi.responses import FileResponse
from datetime import datetime, timedelta, timezone
from typing import Literal, Dict, Any, List, Optional, Tuple
from contextlib import asynccontextmanager, suppress

from fastapi import (
    Query,
    FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Depends, Request,
)
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from src.config_loader import config
from src.mt5_connector import mt5_connector
from src.market_data import market_data
from src.market_structure import market_structure
from src.liquidity import liquidity
from src.order_blocks import order_blocks
from src.fair_value_gaps import fair_value_gaps
from src.premium_discount import premium_discount
from src.risk_manager import risk_manager
from src.trade_manager import trade_manager
from src.order_executor import order_executor
from src.session_filter import session_filter
from src.news_filter import news_filter
from src.telegram_bot import telegram_bot
from src.trading_controller import trading_controller
from src.dashboard_auth import require_auth, check_websocket_allowed, LOOPBACK_HOSTS
from src.database_manager import (
    StrategyPermission,
    db_manager, ClosedTrade, AccountSnapshot, OpenPosition,
    HealthEvent, BacktestReport, BacktestConfig, TradePlan, AppSettings, OrderRequest, RiskReservation,
)
from src.backtesting.engine import run_backtest_async
from src.backtesting.reports import (
    get_report_summary, list_reports, compare_reports,
)
from src.logger import get_logger

logger = get_logger(__name__)


class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        self.active_connections.append(websocket)
        logger.info(
            "WebSocket connected. Total: %d", len(self.active_connections)
        )

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info(
            "WebSocket disconnected. Total: %d", len(self.active_connections)
        )

    async def broadcast(self, message: Dict):
        payload = jsonable_encoder(message)
        for connection in list(self.active_connections):
            try:
                await asyncio.wait_for(connection.send_json(payload), timeout=2)
            except (RuntimeError, WebSocketDisconnect, OSError, TimeoutError):
                self.disconnect(connection)


manager = ConnectionManager()


async def live_updates_task():
    while True:
        try:
            if manager.active_connections:
                update = await get_live_update()
                await manager.broadcast(update)
        except Exception as e:
            logger.error("Live update error: %s", e)
        await asyncio.sleep(2)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Dashboard backend starting...")
    from dashboard.backend import operator_host
    if config.trading.mode == "BACKTEST" or operator_host.enabled():
        db_manager.create_tables()
    if operator_host.enabled():
        # No prior process task can still be owned by this newly started host.
        from src.database_manager import OperatorRecord
        with db_manager.get_session() as session:
            stale=session.query(OperatorRecord).filter_by(environment="demo",action="start",status="QUEUED")
            stale.update({"status":"UNKNOWN","result":{"reason":"Host restarted before agent registration was recorded"}})

    updates = asyncio.create_task(live_updates_task())
    try:
        yield
    finally:
        await operator_host.stop()
        replay_jobs.shutdown_worker()
        updates.cancel()
        with suppress(asyncio.CancelledError):
            await updates
        logger.info("Dashboard backend shutting down...")


app = FastAPI(
    title="XAU/USD SMC Trading Dashboard",
    description="Real-time trading dashboard for SMC algorithmic trading system",
    version="1.0.0",
    lifespan=lifespan,
)

@app.middleware("http")
async def finish_transport_audit(request:Request,call_next):
    response=await call_next(request)
    key=getattr(request.state,"audit_key",None)
    if key:
        from dashboard.backend.request_audit import finish
        try:
            await asyncio.to_thread(finish,key,response.status_code)
            response.headers["X-Audit-Reference"]=key
        except Exception:
            logger.exception("Request outcome audit unavailable")
            response.headers["X-Audit-Status"]="unknown"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    # Echoing raw invalid input can disclose secrets or fail to serialize NaN.
    return JSONResponse(status_code=422, content={"detail": [
        {key: error[key] for key in ("loc", "msg", "type")} for error in exc.errors()
    ]})


app.add_middleware(
    CORSMiddleware,
    allow_origins=config.dashboard.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------- Pydantic models ----------------

class DashboardInput(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")


class TradeRequest(DashboardInput):
    direction: str
    entry_price: float = Field(gt=0)
    sl_price: float = Field(gt=0)
    tp_price: float = Field(gt=0)
    risk_percent: float = Field(default=1.0, gt=0)
    strategy: str = "manual"
    market_entry: bool = False


class BacktestRequest(DashboardInput):
    name: str
    start_date: str
    end_date: str
    initial_balance: float = Field(default=10000, gt=0)
    risk_percent: float = Field(default=2.0, gt=0, le=100)
    min_risk_reward: float = Field(default=2.0, gt=0)
    timeframes: List[str] = ["m5", "m15", "h1", "h4"]
    sessions: List[str] = ["london", "new_york"]
    strategies: List[str] = ["liquidity_sweep_fvg"]
    spread_pips: float = Field(default=2.0, ge=0)
    slippage_pips: float = Field(default=1.0, ge=0)
    commission_per_lot: float = Field(default=7.0, ge=0)
    swap_enabled: bool = True


class RiskConfigRequest(DashboardInput):
    risk_percent: Optional[float] = None
    max_positions: Optional[int] = None
    max_daily_loss: Optional[float] = None
    max_drawdown: Optional[float] = None
    compound_enabled: Optional[bool] = None
    # M-15: weakening a limit requires explicit confirmation.
    confirm: str = ""


class KillSwitchRequest(DashboardInput):
    active: bool
    confirm: str = ""

_RISK_OVERRIDES_KEY_PREFIX = "risk_config_overrides_"


def _risk_overrides_key(env: str) -> str:
    return f"{_RISK_OVERRIDES_KEY_PREFIX}{env}"


def _read_risk_overrides(env: str) -> Dict[str, Any]:
    """M-15: read persisted risk overrides for the given environment."""
    try:
        row = db_manager.query_one(
            AppSettings, key=_risk_overrides_key(env)
        )
        if row is None or not row.value:
            return {}
        parsed = json.loads(row.value)
        if not isinstance(parsed, dict):
            return {}
        return parsed
    except Exception:
        logger.exception("Could not read risk config overrides.")
        return {}


def _write_risk_overrides(env: str, data: Dict[str, Any]) -> None:
    """M-15: persist overrides. Raises on failure so caller fails closed."""
    payload = json.dumps(data)
    with db_manager.get_session() as session:
        row = (
            session.query(AppSettings)
            .filter_by(key=_risk_overrides_key(env))
            .first()
        )
        if row is None:
            session.add(AppSettings(
                key=_risk_overrides_key(env), value=payload,
            ))
        else:
            row.value = payload


def _validate_risk_request(
    request: "RiskConfigRequest",
    current: Dict[str, Any],
) -> Tuple[Dict[str, Any], bool, List[str]]:
    """M-15: strict validation. Returns (changes, weakening, errors)."""
    changes: Dict[str, Any] = {}
    errors: List[str] = []
    weakening = False

    if request.risk_percent is not None:
        try:
            val = float(request.risk_percent)
        except (TypeError, ValueError):
            errors.append("risk_percent must be a finite number.")
            val = None
        if val is not None:
            if not math.isfinite(val):
                errors.append("risk_percent must be finite.")
            elif val <= 0:
                errors.append("risk_percent must be > 0.")
            else:
                cap = float(current.get("max_risk_percent") or 0.0)
                cur = float(current.get("default_risk_percent") or 0.0)
                if cap > 0 and val > cap:
                    errors.append(
                        f"risk_percent {val} exceeds configured cap "
                        f"{cap}. Edit config/settings.yaml to raise the cap."
                    )
                else:
                    changes["default_risk_percent"] = val
                    if cur > 0 and val > cur:
                        weakening = True

    if request.max_positions is not None:
        try:
            val = int(request.max_positions)
        except (TypeError, ValueError):
            errors.append("max_positions must be an integer.")
            val = None
        if val is not None:
            if val < 1:
                errors.append("max_positions must be >= 1.")
            elif val > 100:
                errors.append("max_positions cannot exceed 100.")
            else:
                cur = int(current.get("max_open_positions") or 0)
                changes["max_open_positions"] = val
                if cur > 0 and val > cur:
                    weakening = True

    if request.max_daily_loss is not None:
        try:
            val = float(request.max_daily_loss)
        except (TypeError, ValueError):
            errors.append("max_daily_loss must be a finite number.")
            val = None
        if val is not None:
            if not math.isfinite(val):
                errors.append("max_daily_loss must be finite.")
            elif val <= 0:
                errors.append("max_daily_loss must be > 0.")
            elif val > 100:
                errors.append("max_daily_loss cannot exceed 100%.")
            else:
                cur = float(current.get("daily_loss_limit_percent") or 0.0)
                changes["daily_loss_limit_percent"] = val
                if cur > 0 and val > cur:
                    weakening = True

    if request.max_drawdown is not None:
        try:
            val = float(request.max_drawdown)
        except (TypeError, ValueError):
            errors.append("max_drawdown must be a finite number.")
            val = None
        if val is not None:
            if not math.isfinite(val):
                errors.append("max_drawdown must be finite.")
            elif val <= 0:
                errors.append("max_drawdown must be > 0.")
            elif val > 100:
                errors.append("max_drawdown cannot exceed 100%.")
            else:
                cur = float(
                    current.get("max_account_drawdown_percent") or 0.0
                )
                changes["max_account_drawdown_percent"] = val
                if cur > 0 and val > cur:
                    weakening = True

    if request.compound_enabled is not None:
        if not isinstance(request.compound_enabled, bool):
            errors.append("compound_enabled must be a boolean.")
        else:
            cur = bool(current.get("compound_enabled") or False)
            changes["compound_enabled"] = request.compound_enabled
            if cur and not request.compound_enabled:
                # Turning compounding off means position size stops
                # adapting to reduced equity — a safety regression.
                weakening = True

    return changes, weakening, errors
# ---------------- Endpoints ----------------

@app.get("/api/health")
async def health_check():
    """Liveness probe; unauthenticated, leaks nothing beyond 'up'."""
    return {
        "status": "ok",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/system-health", dependencies=[Depends(require_auth)])
async def system_health():
    import shutil
    from sqlalchemy import text
    try:
        with db_manager.get_session() as session:
            session.execute(text("SELECT id FROM app_settings LIMIT 1")).first()
        database = "readable"
    except Exception:
        logger.exception("Journal read health check failed")
        database = "unavailable"
    disk = shutil.disk_usage(replay_jobs.HISTORY.parent)
    return {"journal":database,"free_bytes":disk.free,"total_bytes":disk.total,
            "observed_at":datetime.now(timezone.utc).isoformat()}


<<<<<<< HEAD
from src.dashboard_auth import ControlBudget
_login_budget = ControlBudget(maximum=8,seconds=60)


class PasswordLogin(DashboardInput):
    name: str = Field(min_length=1,max_length=36)
    password: str = Field(min_length=1,max_length=128)


@app.post("/api/session/login")
def password_login(body:PasswordLogin,request:Request):
    from src.operator_sessions import login
    import time
    if not request.client or request.client.host not in LOOPBACK_HOSTS:
        raise HTTPException(403,"Localhost only")
    if not config.dashboard.secret_key:
        raise HTTPException(503,"Dashboard authentication not configured")
    if not _login_budget.allow(time.monotonic()):
        raise HTTPException(429,"Too many sign-in attempts")
    token=login(body.name,body.password)
    if not token:raise HTTPException(401,"Sign-in failed")
    return JSONResponse({"session":token},headers={"Cache-Control":"no-store"})


@app.post("/api/session/logout",dependencies=[Depends(require_auth)])
def password_logout(request:Request):
    from src.operator_sessions import PREFIX,revoke
    token=request.headers["authorization"][7:].strip()
    if token.startswith(PREFIX):revoke(token)
    return {"signed_out":True}


=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
@app.get("/api/operator-session", dependencies=[Depends(require_auth)])
def operator_session():
    from src.dashboard_auth import identity
    name,role=identity.get()
    return {"authenticated": True,"role":role,"name":name}


def _current_account():
    if not mt5_connector.is_connected() or not mt5_connector.update_account_info():
        return None
    account = mt5_connector.get_account_info()
    mode = config.trading.mode
    if (not account or mode not in {"DEMO", "LIVE"}
            or account.is_demo != (mode == "DEMO")
            or account.trade_mode != ("DEMO" if mode == "DEMO" else "REAL")
            or account.login != config.mt5.login
            or account.server != config.mt5.server):
        return None
    return account


@app.get("/api/execution-journal", dependencies=[Depends(require_auth)])
async def execution_journal():
    """Local durable state, explicitly separate from current broker exposure."""
    env = config.trading.mode.lower()
    with db_manager.get_session() as session:
        held = session.query(RiskReservation).filter_by(environment=env, status="active").all()
        rows = (session.query(OrderRequest).filter_by(environment=env)
                .order_by(OrderRequest.id.desc()).limit(100).all())
        requests = [{"id": r.id, "symbol": r.symbol, "volume": r.volume, "ticket": r.mt5_ticket,
                     "status": r.status, "at": r.timestamp.isoformat() + "Z"} for r in rows]
    return {"mode": env.upper(), "observed_at": datetime.now(timezone.utc).isoformat(),
            "reserved_risk": sum(r.risk_amount for r in held), "reservations": len(held),
            "entries_blocked_by_request": order_executor.has_unresolved_reconciliation(),
            "requests": requests}


class StrategyUpdate(DashboardInput):
    buy: bool = Field(strict=True)
    sell: bool = Field(strict=True)
    revision: int = Field(ge=0)


@app.get("/api/strategies", dependencies=[Depends(require_auth)])
async def strategy_permissions():
    env = config.trading.mode.lower()
    with db_manager.get_session() as session:
        rows = []
        for name in config.smc.strategies:
            rule = StrategyPermission.latest(session,env,name)
            rows.append(dict(name=name,buy=rule.buy if rule else True,sell=rule.sell if rule else True,
                             revision=rule.id if rule else 0,alignment=config.smc.strategy_alignment.get(name,{})))
    from src.live_session import armed
    from src.dashboard_auth import identity
    return {"mode":env.upper(),"editable":identity.get()[1]=="operator" and env in ("demo","live") and bool(_current_account()) and (env!="live" or armed()),"strategies":rows}


@app.put("/api/strategies/{name}", dependencies=[Depends(require_auth)])
async def change_strategy(name: str, body: StrategyUpdate):
    from sqlalchemy import text
    env = config.trading.mode.lower()
    from src.live_session import armed
    if env not in ("demo","live") or not _current_account() or (env=="live" and not armed()):
        raise HTTPException(409,"A verified broker account is required")
    if name not in config.smc.strategies:
        raise HTTPException(422,"Unknown configured strategy")
    with db_manager.get_session() as session:
        session.execute(text("BEGIN IMMEDIATE"))
        rule = StrategyPermission.latest(session,env,name)
        if body.revision != (rule.id if rule else 0):
            raise HTTPException(409,"Strategy changed; refresh before editing")
        if rule and ((body.buy and not rule.buy) or (body.sell and not rule.sell)) and not market_data.health_report().get("ok"):
            raise HTTPException(409,"Fresh quotes and completed strategy frames required to re-enable entries")
        session.add(StrategyPermission(environment=env,strategy=name,buy=body.buy,sell=body.sell))
        from uuid import uuid4
        from src.database_manager import OperatorRecord
        from src.dashboard_auth import identity
        stamp=datetime.now(timezone.utc).isoformat()
        session.add(OperatorRecord(id=str(uuid4()),environment=env,operator=identity.get()[0],action="directions",
            target="strategy:"+name,fingerprint=str(body.revision),requested=stamp,completed=stamp,status="SUCCEEDED",
            result={"buy":body.buy,"sell":body.sell}))

    return {"updated":name}


@app.get("/api/plans", dependencies=[Depends(require_auth)])
async def list_plans(before: int | None = Query(None,gt=0), limit: int = Query(30,ge=1,le=100)):
    mode = config.trading.mode.lower()
    with db_manager.get_session() as session:
        query = session.query(TradePlan).filter_by(environment=mode)
        if before is not None:
            query = query.filter(TradePlan.id < before)
        rows = query.order_by(TradePlan.id.desc()).limit(limit+1).all()
        fields = ("id","timestamp","direction","symbol","strategy","entry_price","sl_price","tp_price",
                  "risk_reward","expiry_time","status","reason","invalidated_reason","setup_state","reconfirmation")
        return {"mode":mode.upper(),"plans":[{k:getattr(p,k) for k in fields} for p in rows[:limit]],
                "next":rows[limit-1].id if len(rows)>limit else None}


@app.get("/api/status", dependencies=[Depends(require_auth)])
async def get_status():
    from src import live_session
    account = _current_account()
    controller_status = trading_controller.status()

    active_plans = []
    try:
        with db_manager.get_session() as session:
            plans = (
                session.query(TradePlan)
                .filter(
                    TradePlan.environment == config.trading.mode.lower(),
                    TradePlan.status == "WAITING",
                )
                .all()
            )
            active_plans = [
                {
                    "direction": p.direction,
                    "strategy": p.strategy,
                    "entry_price": p.entry_price,
                    "sl": p.sl_price,
                    "tp": p.tp_price,
                    "expiry": p.expiry_time.isoformat(),
                }
                for p in plans
            ]
    except Exception as e:
        active_plans = None
        logger.error("Failed to fetch active trade plans: %s", e)

    return {
        "bot_state": controller_status.state,
        "agent_registered": controller_status.agent_registered,
        "kill_switch_active": controller_status.kill_switch,
        "trading_mode": controller_status.mode,
        "live_console_grant": live_session.armed(),
        "demo_mutations_enabled": config.demo_trading_enabled,
        "mt5_connected": bool(account) and controller_status.mt5_connected,
        "account": (
            {
                "login": None,  # Do not export the broker account identifier.
                "server": account.server,
                "margin_mode": getattr(account,"margin_mode",None),
                "is_demo": account.is_demo,
                "currency": account.currency,
                "trade_allowed": account.trade_allowed,
                "balance": account.balance,
                "equity": account.equity,
                "free_margin": account.free_margin,
                "margin_level": account.margin_level,
            }
            if account else None
        ),
        "market_data": {
            "symbol": mt5_connector.get_symbol_name(),
            "last_update": (market_data.get_current_tick() or {}).get("time"),
        },
        "trading_paused": trading_controller.entry_observation()["paused"],
        "last_gate": trading_controller.entry_observation()["last_gate"],
        "quote_health": market_data.health_report(),
        "telegram_polling": telegram_bot.polling_health(),
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "active_strategies": config.smc.strategies,
        "active_plans": active_plans,
    }


@app.get("/api/operator-config", dependencies=[Depends(require_auth)])
def operator_config():
    from dataclasses import asdict
    return {"trading": asdict(config.trading), "risk": asdict(config.risk),
            "sessions": asdict(config.sessions), "strategy": asdict(config.smc),
            "management": asdict(config.trade_management), "frames": asdict(config.timeframes)}


@app.get("/api/account", dependencies=[Depends(require_auth)])
async def get_account():
    account = _current_account()
    if not account:
        raise HTTPException(status_code=503, detail="Account not connected")

    today_start = risk_manager._get_risk_day_start_utc()
    if today_start is None:
        raise HTTPException(status_code=503, detail="Broker-day boundary unavailable.")
    env = config.trading.mode.lower()
    with db_manager.get_session() as session:
        trades = (
            session.query(ClosedTrade)
            .filter(
                ClosedTrade.environment == env,
                ClosedTrade.time_close >= today_start,
                ClosedTrade.time_close < today_start + timedelta(days=1),
            )
            .all()
        )
    daily_pl = sum(t.net_profit for t in trades)
    positions = mt5_connector.get_positions()
    if positions is None:
        raise HTTPException(status_code=503, detail="Position query unavailable")

    return {
        "login": None,  # Do not export the broker account identifier.
        "server": account.server,
        # Personal account names are not part of monitoring telemetry.
        "company": account.company,
        "currency": account.currency,
        "leverage": account.leverage,
        "balance": account.balance,
        "equity": account.equity,
        "margin": account.margin,
        "free_margin": account.free_margin,
        "margin_level": account.margin_level,
        "is_demo": account.is_demo,
        "trade_allowed": account.trade_allowed,
        "trade_expert": account.trade_expert,
        "daily_pl": daily_pl,
        "floating_pl": sum(p["profit"] for p in positions),
    }


@app.get("/api/market", dependencies=[Depends(require_auth)])
async def get_market():
    tick = market_data.get_current_tick()
    session_info = market_data.get_session_info()

    h4_structure = market_structure.get_structure("h4")
    h1_structure = market_structure.get_structure("h1")
    m15_structure = market_structure.get_structure("m15")
    m5_structure = market_structure.get_structure("m5")

    data = config.data
    pip = getattr(mt5_connector.get_symbol_info(), "pip_size", None) if tick else None
    spread_price = tick["ask"] - tick["bid"] if tick else None
    spread_pips = spread_price/pip if pip and math.isfinite(pip) and pip>0 else None
    def _s(tf,s):
        candle = market_data.get_latest_closed_candle(tf)
        fresh, reason = market_data.is_timeframe_fresh(tf)
        return {
            "bias":s.bias if s else None, "bos":s.structure.bos_detected if s else None,
            "choch":s.structure.choch_detected if s else None,
            "analysis_time":s.timestamp if s else None,"last_closed_open_utc":candle.timestamp if candle else None,
            "fresh":fresh,"freshness_reason":reason,"rate_profile":data.timestamp_zones.get("rate","UTC"),
            "swing_high":s.swing_highs[-1].price if s and s.swing_highs else None,
            "swing_low":s.swing_lows[-1].price if s and s.swing_lows else None,
        }

    return {
        "tick": tick,
        "session": session_info,
        "pip_size":pip,"spread_price":spread_price,
        "zones":{tf:{"order_blocks":order_blocks.get_ob_details(tf),"gaps":fair_value_gaps.get_fvg_details(tf)}
                 for tf in ("h4","h1","m15","m5")},
        "structure": {tf:_s(tf,s) for tf,s in (("h4",h4_structure),("h1",h1_structure),("m15",m15_structure),("m5",m5_structure))},
        "liquidity": {
            "m15_buy_swept": liquidity.was_buy_side_swept("m15"),
            "m15_sell_swept": liquidity.was_sell_side_swept("m15"),
            "h1_buy_levels": len(liquidity.get_buy_side_liquidity("h1")),
            "h1_sell_levels": len(liquidity.get_sell_side_liquidity("h1")),
        },
        "order_blocks": {
            "m15_bullish": len(order_blocks.get_active_bullish_obs("m15")),
            "m15_bearish": len(order_blocks.get_active_bearish_obs("m15")),
            "m5_bullish": len(order_blocks.get_active_bullish_obs("m5")),
            "m5_bearish": len(order_blocks.get_active_bearish_obs("m5")),
        },
        "fvgs": {
            "m5_bullish": len(fair_value_gaps.get_active_bullish_fvgs("m5")),
            "m5_bearish": len(fair_value_gaps.get_active_bearish_fvgs("m5")),
            "m15_bullish": len(fair_value_gaps.get_active_bullish_fvgs("m15")),
            "m15_bearish": len(fair_value_gaps.get_active_bearish_fvgs("m15")),
        },
        "premium_discount": {
            "h4": premium_discount.get_zone("h4"),
            "h1": premium_discount.get_zone("h1"),
            "m15": premium_discount.get_zone("m15"),
            "m5": premium_discount.get_zone("m5"),
        },
        "spread_pips": spread_pips,
        "high_spread":spread_pips > config.trade_management.max_spread_pips if spread_pips is not None else None,
    }


@app.get("/api/monitor/activity", dependencies=[Depends(require_auth)])
async def monitor_activity():
    env = config.trading.mode.lower()
    account = _current_account()
    orders = mt5_connector.get_orders() if account else None
    with db_manager.get_session() as session:
        plans = session.query(TradePlan).filter_by(environment=env).order_by(TradePlan.id.desc()).limit(50)
        recent_health = [{"at": h.timestamp.isoformat()+"Z", "paused": h.paused, "reason": h.reason}
                         for h in session.query(HealthEvent).filter_by(environment=env).order_by(HealthEvent.id.desc()).limit(25)]
        signals = [{"id": p.id, "at": p.timestamp.isoformat(), "strategy": p.strategy,
                    "direction": p.direction, "status": p.status} for p in plans]
    return {"can_cancel": operator_broker_allowed() if orders else False, "pending": None if orders is None else [
                {key: row.get(key) for key in ("ticket","symbol","type","volume","price_open","sl","tp")}
                for row in orders], "signals": signals, "health_events": recent_health}


def operator_broker_allowed():
    from src.live_session import armed
    from src.dashboard_auth import identity
    return bool(identity.get()[1]=="operator" and trading_controller.status().agent_registered and _current_account() and
                ((config.is_live and armed()) or (config.trading.mode=="DEMO" and config.demo_trading_enabled)))


@app.get("/api/positions", dependencies=[Depends(require_auth)])
async def get_positions():
    if not _current_account():
        raise HTTPException(503, "Current broker account is not verified")
    positions = mt5_connector.get_positions()
    if positions is None:
        raise HTTPException(status_code=503, detail="Broker positions unavailable.")

    allowed = operator_broker_allowed()
    result = []
    for pos in positions:
        pos_state = trade_manager.get_position_state(pos["ticket"])
        r_multiple = trade_manager._current_r(pos_state, pos["price_current"]) if pos_state else None

        result.append({
            "ticket": pos["ticket"],
            "identifier": pos.get("identifier"),
            "magic": pos.get("magic"),
            "direction": pos["type"],
            "symbol": pos["symbol"],
            "volume": pos["volume"],
            "entry": pos["price_open"],
            "current": pos["price_current"],
            "sl": pos["sl"],
            "tp": pos["tp"],
            "profit": pos["profit"],
            "swap": pos["swap"],
            "commission": pos.get("commission", 0.0),
            "r_multiple": round(r_multiple, 2) if r_multiple is not None else None,
            "manageable": bool(allowed and pos_state and pos.get("identifier") and pos.get("magic")==config.trading.magic_number and pos["symbol"]==config.trading.symbol),
            "entry_time":pos["time_open"],"observed_at":datetime.now(timezone.utc),
            "strategy": (pos.get("comment") or "").replace("SMC_", ""),
            "duration_hours": round(
                (datetime.now(timezone.utc) - pos["time_open"]).total_seconds()
                / 3600,
                1,
            ),
        })
    return {"positions": result, "count": len(result)}


@app.get("/api/history", dependencies=[Depends(require_auth)])
<<<<<<< HEAD
async def get_history(limit: int = Query(50, ge=1, le=500), before: int | None = None):
    env = config.trading.mode.lower()
    with db_manager.get_session() as session:
        query=session.query(ClosedTrade).filter_by(environment=env)
        if before is not None:
            anchor=query.filter_by(id=before).one_or_none()
            if anchor is None:raise HTTPException(404,"Unknown history cursor")
            query=query.filter((ClosedTrade.time_close<anchor.time_close) |
                               ((ClosedTrade.time_close==anchor.time_close)&(ClosedTrade.id<anchor.id)))
        fetched=query.order_by(ClosedTrade.time_close.desc(),ClosedTrade.id.desc()).limit(limit+1).all()
        trades=fetched[:limit]
        cursor=trades[-1].id if len(fetched)>limit else None
=======
async def get_history(limit: int = Query(50, ge=1, le=500)):
    trades = db_manager.get_closed_trades(
        config.trading.mode.lower(), limit
    )
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
    result = [
        {
            "id": t.id,
            "ticket": t.ticket,
            "direction": t.direction,
            "symbol": t.symbol,
            "entry_time": t.time_open.isoformat(),
            "exit_time": t.time_close.isoformat(),
            "entry_price": t.price_open,
            "exit_price": t.price_close,
            "sl": t.sl,
            "tp": t.tp,
            "volume": t.volume,
            "gross_profit": t.profit,
<<<<<<< HEAD
            "commission":t.commission, "swap":t.swap,
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
            "net_profit": t.net_profit,
            "realized_r": t.realized_r,
            "risk_percent": t.risk_percent,
            "strategy": t.strategy,
            "exit_reason": t.exit_reason,
            "duration_hours": t.duration_hours,
        }
        for t in trades
    ]
<<<<<<< HEAD
    return {"trades": result, "count": len(result), "next_cursor":cursor}
=======
    return {"trades": result, "count": len(result)}
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8


@app.get("/api/reports/closed", dependencies=[Depends(require_auth)])
async def closed_report(day: str, period: str = "daily", zone: str = "UTC"):
    """Calendar day, ISO week or calendar month in an explicit operator timezone."""
    from datetime import date, timedelta
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    from sqlalchemy import func
    try:
        selected = date.fromisoformat(day)
        tz = ZoneInfo(zone)
        if period == "weekly":
            selected -= timedelta(days=selected.weekday())
            end = selected + timedelta(days=7)
        elif period == "monthly":
            selected = selected.replace(day=1)
            end = (selected + timedelta(days=32)).replace(day=1)
        elif period == "daily":
            end = selected + timedelta(days=1)
        else:
            raise ValueError
        def utc_boundary(d):
            return datetime.combine(d, datetime.min.time(), tz).astimezone(timezone.utc).replace(tzinfo=None)
        start, stop = utc_boundary(selected), utc_boundary(end)
    except (ValueError, ZoneInfoNotFoundError, OverflowError):
        raise HTTPException(422, "Invalid calendar date, period or IANA timezone")
    with db_manager.get_session() as session:
        rows = (session.query(ClosedTrade.strategy, ClosedTrade.direction, func.count(ClosedTrade.id),
                              func.sum(ClosedTrade.net_profit),func.sum(ClosedTrade.commission),func.sum(ClosedTrade.swap))
                .filter(ClosedTrade.environment==config.trading.mode.lower(), ClosedTrade.time_close>=start,
                        ClosedTrade.time_close<stop).group_by(ClosedTrade.strategy,ClosedTrade.direction)
                .order_by(ClosedTrade.strategy,ClosedTrade.direction).all())
    return {"mode":config.trading.mode,"start":start.isoformat()+"Z","end":stop.isoformat()+"Z","zone":zone,
            "count":sum(r[2] for r in rows),"net":sum(r[3] for r in rows),
            "groups":[dict(strategy=s,direction=d,trades=n,net=p,commission=c,swap=w) for s,d,n,p,c,w in rows]}


@app.get("/api/performance", dependencies=[Depends(require_auth)])
async def get_performance(start: str = "", end: str = "", strategy: str = "", direction: Literal["BUY","SELL",""] = "", market_session: Literal["","asian","london","new_york","outside"]=""):
    env = config.trading.mode.lower()
    with db_manager.get_session() as session:
        query=session.query(ClosedTrade).filter(ClosedTrade.environment==env)
        try:
            first=datetime.strptime(start,"%Y-%m-%d") if start else None
            stop=datetime.strptime(end,"%Y-%m-%d")+timedelta(days=1) if end else None
            if first and stop and first>=stop:raise ValueError()
        except (ValueError,OverflowError):
            raise HTTPException(422,"Invalid UTC date range")
        if first:query=query.filter(ClosedTrade.time_close>=first)
        if stop:query=query.filter(ClosedTrade.time_close<stop)
        if strategy:query=query.filter(ClosedTrade.strategy==strategy)
        if direction:query=query.filter(ClosedTrade.direction==direction)
        trades=query.order_by(ClosedTrade.time_close,ClosedTrade.id).all()

    from src.session_filter import SessionFilter
    schedule=SessionFilter()
    if market_session:
        def member(trade):
            opened=trade.time_open.replace(tzinfo=timezone.utc) if trade.time_open.tzinfo is None else trade.time_open
            return market_session in schedule.category_at(opened).split("+")
        trades=[trade for trade in trades if member(trade)]

    if not trades:
        return {"trades": 0, "message": "No trades yet"}

    total = len(trades)
    winners = [t for t in trades if t.net_profit > 0]
    losers = [t for t in trades if t.net_profit < 0]
    win_rate = len(winners) / total * 100
    gross_profit = sum(t.net_profit for t in winners)
    gross_loss = abs(sum(t.net_profit for t in losers))
    net_profit = sum(t.net_profit for t in trades)
    profit_factor = (
        gross_profit / gross_loss if gross_loss > 0 else float("inf")
    )

    snapshots = [] if strategy or direction or market_session else [s for s in db_manager.get_account_snapshots(env, 500) if (not first or s.timestamp>=first) and (not stop or s.timestamp<stop)]
    equity_curve = [
        {
            "time": s.timestamp.isoformat(),
            "equity": s.equity,
            "balance": s.balance,
        }
        for s in reversed(snapshots)
    ]

    from collections import defaultdict
    monthly = defaultdict(float)
    groups = {k: defaultdict(float) for k in ("daily", "strategy", "direction", "session")}
    durations, multiples = [], []
    for trade in trades:
        opened = trade.time_open.replace(tzinfo=timezone.utc) if trade.time_open.tzinfo is None else trade.time_open
        for key, bucket in (("daily", trade.time_close.strftime("%Y-%m-%d")),
                            ("strategy", trade.strategy or "unattributed"),
                            ("direction", trade.direction), ("session", schedule.category_at(opened))):
            groups[key][bucket] += trade.net_profit
        durations.append((trade.time_close-trade.time_open).total_seconds()/3600)
        multiples.append(trade.realized_r)
        monthly[trade.time_close.strftime("%Y-%m")] += trade.net_profit
    peak = None
    dd = pct = None
    for sample in equity_curve:
        equity = sample["equity"]
        if equity is None or not math.isfinite(equity):
            continue
        peak = max(peak, equity) if peak is not None else equity
        if peak > 0:
            sample["drawdown_pct"] = 100 * (peak-equity) / peak
            dd = max(dd or 0.0, peak - equity)
            pct = max(pct or 0.0, 100 * (peak - equity) / peak)

<<<<<<< HEAD
    from statistics import mean,median
    from itertools import groupby
    streaks = [(side,sum(1 for _ in block)) for side,block in groupby(
        trades,key=lambda trade: (trade.net_profit>0)-(trade.net_profit<0))]
    annual = defaultdict(float)
    for month,net in monthly.items():annual[month[:4]]+=net

=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
    return {
        "contributors":[dict(id=t.id,ticket=t.ticket,strategy=t.strategy,direction=t.direction,net=t.net_profit,closed=t.time_close.isoformat()+"Z") for t in reversed(trades[-100:])],
        "total_trades": total,
        "winning_trades": len(winners),
        "losing_trades": len(losers),
        "win_rate": round(win_rate, 1),
        "profit_factor": (
            round(profit_factor, 2)
            if profit_factor != float("inf")
            else "inf"
        ),
        "net_profit": round(net_profit, 2),
        "gross_profit": round(gross_profit, 2),
        "gross_loss": round(gross_loss, 2),
        "largest_win": max((t.net_profit for t in winners), default=None),
        "largest_loss": min((t.net_profit for t in losers), default=None),
        "avg_win": round(gross_profit / len(winners), 2) if winners else 0,
        "avg_loss": round(gross_loss / len(losers), 2) if losers else 0,
        "expectancy": round(net_profit / total, 2),
        "max_drawdown": dd,
        "max_drawdown_pct": pct,
        "drawdown_sample_count": len(equity_curve),
        "equity_curve": equity_curve,
        "monthly_net_profit": dict(monthly),
<<<<<<< HEAD
        "annual_net_profit": dict(annual),
        "average_r": mean(multiples),
        "median_r": median(multiples),
        "average_holding_hours": mean(durations),
        "max_consecutive_wins": max((length for side,length in streaks if side==1),default=0),
        "max_consecutive_losses": max((length for side,length in streaks if side==-1),default=0),
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
        "net_by": groups,
        "holding_hours": durations,
        "realized_r": multiples,
        "journal_costs": {"commission": sum(t.commission for t in trades), "swap": sum(t.swap for t in trades),
                          "spread": None, "slippage": None},
    }


from dashboard.backend import replay_jobs
from dashboard.backend import operator as operator_api
app.include_router(operator_api.router)
app.include_router(replay_jobs.router)
<<<<<<< HEAD
from dashboard.backend.notifications import router as notification_router
app.include_router(notification_router)
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
REPLAYS = replay_jobs.HISTORY / "reports"
_REPLAY_FILES = {"report.json":"application/json","ledger.csv":"text/csv","summary.csv":"text/csv"}


def _replay_folder(name):
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}",name):
        child = REPLAYS / name
        if child.is_dir() and not child.is_symlink():
            return child
    return None


@app.get("/api/replays", dependencies=[Depends(require_auth)])
def replay_list():
    if not REPLAYS.exists():
        return {"reports":[]}
    return {"reports":sorted(p.name for p in REPLAYS.iterdir() if _replay_folder(p.name)
                             and all((p/k).is_file() and not (p/k).is_symlink() for k in _REPLAY_FILES))}


@app.get("/api/replays/{name}/{filename}", dependencies=[Depends(require_auth)])
def replay_export(name: str, filename: str):
    folder = _replay_folder(name)
    media_type = {**_REPLAY_FILES, "summary.pdf":"application/pdf","summary.html":"application/octet-stream"}.get(filename)
    if not folder or not media_type:
        raise HTTPException(404, "Report not found")
    path=folder/filename
    if not path.is_file() or path.is_symlink():
        raise HTTPException(404, "Report not available")
    return FileResponse(path,filename=name+"-"+filename,media_type=media_type)


@app.get("/api/backtests", dependencies=[Depends(require_auth)])
async def get_backtests():
    return {"reports": list_reports(50)}


@app.get("/api/backtests/{report_id}", dependencies=[Depends(require_auth)])
async def get_backtest(report_id: int):
    summary = get_report_summary(report_id)
    if not summary:
        raise HTTPException(status_code=404, detail="Report not found")
    return summary


@app.post("/api/backtests", dependencies=[Depends(require_auth)])
async def run_backtest(request: BacktestRequest):
    if config.trading.mode == "LIVE":
        raise HTTPException(409, "Run historical analysis in a separate BACKTEST process.")
    try:
        start_date = datetime.fromisoformat(request.start_date)
        end_date = datetime.fromisoformat(request.end_date)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid date format. Use ISO format.",
        )

    if start_date.utcoffset() is None or end_date.utcoffset() is None or end_date <= start_date:
        raise HTTPException(status_code=400, detail="Backtest requires ordered timestamps with explicit UTC offsets.")

    bt_config = BacktestConfig(
        name=request.name,
        start_date=start_date.astimezone(timezone.utc),
        end_date=end_date.astimezone(timezone.utc),
        initial_balance=request.initial_balance,
        risk_percent=request.risk_percent,
        min_risk_reward=request.min_risk_reward,
        timeframes=request.timeframes,
        sessions=request.sessions,
        strategies=request.strategies,
        spread_pips=request.spread_pips,
        slippage_pips=request.slippage_pips,
        commission_per_lot=request.commission_per_lot,
        swap_enabled=request.swap_enabled,
        data_source="mt5",
    )

    try:
        config_id = db_manager.add(bt_config)
    except Exception as exc:
        logger.exception("Could not persist backtest config.")
        raise HTTPException(
            status_code=500,
            detail="Could not save backtest configuration",
        )

    # Phase 4A: pass the integer ID (not the object) and let
    # run_backtest_async resolve the config itself.
    asyncio.create_task(run_backtest_async(config_id))
    return {"config_id": config_id, "status": "started"}


@app.post("/api/trade", dependencies=[Depends(require_auth)])
async def execute_trade(request: TradeRequest):
    """Manual trade; funnels through trading_controller -> agent gate."""
    from src.smc_strategy import (
        TradeSignal, SignalDirection, StrategyType, ManualOrigin, Confirmation,
    )

    try:
        direction = SignalDirection(request.direction.upper())
    except ValueError:
        raise HTTPException(
            status_code=400, detail="direction must be BUY or SELL",
        )

    if request.strategy != "manual":
        raise HTTPException(400, "A manual request cannot assert an automated strategy identity")
    strategy = ManualOrigin.MANUAL

    signal = TradeSignal(
        timestamp=datetime.now(timezone.utc),
        symbol=config.trading.symbol,
        direction=direction,
        entry_price=request.entry_price,
        sl_price=request.sl_price,
        tp_price=request.tp_price,
        lot_size=0,
        risk_percent=request.risk_percent,
        risk_reward=0,
        strategy=strategy,
        confirmations=[Confirmation("Manual", True, "Manual trade")],
        timeframe_analysis={},
        entry_tf="m5",
        setup_tf="m15",
        structure_tf="h1",
        bias_tf="h4",
    )

    result = trading_controller.submit_manual_trade(signal, market_entry=request.market_entry)

    if result.success:
        try:
            await telegram_bot.notify_new_trade(signal, result)
        except Exception:
            logger.exception("Telegram notify_new_trade failed.")
        return {
            "success": True,
            "ticket": (
                result.order_result.ticket
                if result.order_result else None
            ),
            "pending": result.pending,
        }
    return {"success": False, "error": result.error}


@app.post("/api/control/revoke_live", dependencies=[Depends(require_auth)])
async def revoke_live():
    from src import live_session
    live_session.revoke()
    return {"live_console_grant": False}


@app.post("/api/control/pause", dependencies=[Depends(require_auth)])
async def pause_trading():
    return trading_controller.pause()


@app.post("/api/control/resume", dependencies=[Depends(require_auth)])
async def resume_trading():
    if config.is_live and not operator_broker_allowed():raise HTTPException(409,"Independent LIVE authorization required")
    return trading_controller.resume()


@app.post("/api/control/shutdown", dependencies=[Depends(require_auth)])
async def shutdown_bot():
    return trading_controller.shutdown()


@app.post(
    "/api/control/close_position/{ticket}",
    dependencies=[Depends(require_auth)],
)
async def close_position(ticket: int):
    if not operator_broker_allowed(): raise HTTPException(409,"Account or independent trading permission unavailable")
    return trading_controller.close_position(ticket)


class PositionCommand(DashboardInput):
    identifier: int = Field(gt=0)
    volume: float = Field(gt=0)
    sl: float = Field(ge=0)
    tp: float = Field(ge=0)
    action: Literal["partial","sl","tp","break_even","trailing","close"]
    value: float | None = Field(None,gt=0)


@app.post("/api/control/manage/{ticket}", dependencies=[Depends(require_auth)])
async def manage_position(ticket:int, command:PositionCommand):
    from src.position_controls import manage
    if ticket<=0 or not operator_broker_allowed():
        raise HTTPException(409,"Management requires the registered trading agent")
    try:
        return manage(ticket,command)
    except ValueError as exc:
        logger.warning("Position management rejected: %s",exc)
        raise HTTPException(409,"Management rejected. Verify ownership, prior actions, quote and volume.")
    except Exception:
        logger.exception("Position management interrupted")
        raise HTTPException(503,"Outcome unavailable. Reconcile the position before further action.")


@app.post("/api/control/close_all", dependencies=[Depends(require_auth)])
async def close_all_positions():
    if not operator_broker_allowed():raise HTTPException(409,"Account or independent trading permission unavailable")
    return trading_controller.close_all()


@app.post(
    "/api/control/emergency_stop", dependencies=[Depends(require_auth)]
)
async def emergency_stop():
    if config.is_live and not operator_broker_allowed():raise HTTPException(409,"Independent LIVE authorization required for dashboard flattening")
    return trading_controller.emergency_stop(reason="dashboard")


@app.post(
    "/api/control/clear_emergency", dependencies=[Depends(require_auth)]
)
async def clear_emergency():
    return trading_controller.clear_emergency()


@app.post(
    "/api/control/kill_switch", dependencies=[Depends(require_auth)]
)
async def set_kill_switch(request: KillSwitchRequest):
    """Explicit kill-switch control. Deactivation requires confirmation."""
    if not request.active and request.confirm != "I_UNDERSTAND":
        raise HTTPException(
            status_code=400,
            detail=(
                "To deactivate the kill switch, 'confirm' must be "
                "'I_UNDERSTAND'."
            ),
        )
    return trading_controller.set_kill_switch(
        request.active, reason="dashboard"
    )


@app.get("/api/risk", dependencies=[Depends(require_auth)])
async def get_risk_status():
    return risk_manager.check_risk_limits()


@app.post("/api/risk/config", dependencies=[Depends(require_auth)])
async def update_risk_config(request: RiskConfigRequest):
    """Update (tighten) risk configuration overrides.

    Security model
    --------------
    * Authentication: enforced by the standard bearer-token
      ``require_auth`` dependency — identical to every other
      state-changing endpoint here.
    * Authorization: only operators holding the dashboard token may
      call this endpoint (same boundary as pause / resume /
      kill-switch).
    * Validation: every field is bounds-checked. NaN, infinities,
      non-positive values, and values above the configured YAML cap
      are rejected with HTTP 400 *before* any write happens.
    * Direction: tightening is accepted directly. Weakening requires
      ``confirm='I_UNDERSTAND'`` (mirroring the kill-switch pattern).
    * Persistence: accepted changes are merged into ``AppSettings``
      under ``risk_config_overrides_<env>`` (durable + auditable),
      with read-back verification.
    * Effect: this endpoint **does not** hot-reload the running bot.
      ``risk_manager`` snapshots its config at construction and YAML
      remains authoritative. Apply overrides by editing
      ``config/settings.yaml`` and restarting.
    """
    env = config.trading.mode.lower()

    try:
        current_risk = config.risk
    except Exception:
        logger.exception("Could not read current risk config.")
        raise HTTPException(
            status_code=500,
            detail="Current risk configuration is unreadable.",
        )

    current = {
        "default_risk_percent": float(current_risk.default_risk_percent),
        "max_risk_percent": float(current_risk.max_risk_percent),
        "max_open_positions": int(current_risk.max_open_positions),
        "daily_loss_limit_percent": float(
            current_risk.daily_loss_limit_percent
        ),
        "max_account_drawdown_percent": float(
            current_risk.max_account_drawdown_percent
        ),
        "max_total_open_risk_percent": float(
            current_risk.max_total_open_risk_percent
        ),
        "emergency_drawdown_percent": float(
            current_risk.emergency_drawdown_percent
        ),
        "compound_enabled": bool(current_risk.compound_enabled),
    }

    changes, weakening, errors = _validate_risk_request(
        request, current
    )

    if errors:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Invalid risk configuration.",
                "errors": errors,
            },
        )

    if not changes:
        return {
            "success": True,
            "message": "No changes requested.",
            "current": current,
        }

    if weakening and request.confirm != "I_UNDERSTAND":
        raise HTTPException(
            status_code=400,
            detail={
                "message": (
                    "Weakening risk limits requires confirmation. "
                    "Set confirm='I_UNDERSTAND' to proceed. Preferred "
                    "path: edit config/settings.yaml and restart the "
                    "bot."
                ),
                "requested_changes": changes,
                "current": current,
            },
        )

    try:
        existing = _read_risk_overrides(env)
    except Exception:
        logger.exception("Could not read existing risk overrides.")
        raise HTTPException(
            status_code=500,
            detail="Could not read existing risk overrides.",
        )

    merged = {**existing, **changes}

    try:
        _write_risk_overrides(env, merged)
    except Exception:
        logger.exception("Could not persist risk config overrides.")
        raise HTTPException(
            status_code=500,
            detail="Risk configuration could not be persisted.",
        )

    persisted = _read_risk_overrides(env)
    if persisted != merged:
        logger.critical(
            "Risk override read-back mismatch | wrote=%s read=%s",
            merged, persisted,
        )
        raise HTTPException(
            status_code=500,
            detail="Risk configuration read-back verification failed.",
        )

    logger.warning(
        "RISK OVERRIDES UPDATED | env=%s | weakening=%s | "
        "changes=%s | persisted=%s",
        env, weakening, changes, persisted,
    )

    return {
        "success": True,
        "message": (
            "Overrides persisted to AppSettings. The running bot "
            "continues to use YAML-configured values until it is "
            "restarted with the corresponding YAML changes applied. "
            "This endpoint records operator intent and provides a "
            "validated, authenticated, audit-trailed write path — "
            "it does not hot-reload into the live process, "
            "preserving fail-closed semantics."
        ),
        "previous": current,
        "applied_changes": changes,
        "all_overrides": persisted,
    }


# ---------------- WebSocket ----------------

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    client_host = websocket.client.host if websocket.client else None
    if client_host not in LOOPBACK_HOSTS:
        await websocket.close(code=1008)
        return
    # Authenticate in the first frame so shared secrets never enter URL logs.
    await websocket.accept()
    try:
        provided = await asyncio.wait_for(websocket.receive_text(), timeout=5)
    except WebSocketDisconnect:
        return
    except (TimeoutError, KeyError):
        await websocket.close(code=1008)
        return
    configured = config.dashboard.secret_key

    from src.dashboard_auth import resolve_identity
    allowed, code, reason = check_websocket_allowed(
        client_host, provided, provided if resolve_identity(provided,configured) else configured
    )
    if not allowed:
        logger.warning(
            "WebSocket refused | host=%s | reason=%s",
            client_host, reason,
        )
        await websocket.close(code=code)
        return

    await manager.connect(websocket)
    try:
        while True:
<<<<<<< HEAD
            try:
                await asyncio.wait_for(websocket.receive_text(),timeout=5)
            except TimeoutError:
                pass
            if not resolve_identity(provided,config.dashboard.secret_key):
                await websocket.close(code=1008)
                return
=======
            await websocket.receive_text()  # keep-alive
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
    except WebSocketDisconnect:
        return
    finally:
        manager.disconnect(websocket)


async def get_live_update() -> Dict:
    tick = market_data.get_current_tick()
    account = _current_account()
    positions = mt5_connector.get_positions() if account else None
    controller = trading_controller.status()

    active_plans = []
    try:
        with db_manager.get_session() as session:
            plans = (
                session.query(TradePlan)
                .filter(
                    TradePlan.environment == config.trading.mode.lower(),
                    TradePlan.status == "WAITING",
                )
                .all()
            )
            active_plans = [
                {
                    "direction": p.direction,
                    "strategy": p.strategy,
                    "entry_price": p.entry_price,
                    "sl": p.sl_price,
                    "tp": p.tp_price,
                    "expiry": p.expiry_time.isoformat(),
                }
                for p in plans
            ]
    except Exception:
        active_plans = None
        logger.exception("Could not read active plans for dashboard.")

    pos_data = []
    for pos in positions or []:
        pos_state = trade_manager.get_position_state(pos["ticket"])
        r_mult = trade_manager._current_r(pos_state, pos["price_current"]) if pos_state else 0
        pos_data.append({
            "ticket": pos["ticket"],
            "identifier": pos.get("identifier"),
            "magic": pos.get("magic"),
            "direction": pos["type"],
            "volume": pos["volume"],
            "entry": pos["price_open"],
            "current": pos["price_current"],
            "sl": pos["sl"],
            "tp": pos["tp"],
            "profit": pos["profit"],
            "r_multiple": round(r_mult, 2),
        })

    return {
        "type": "live_update",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tick": tick,
        "account": {"balance": account.balance, "equity": account.equity,
                    "free_margin": account.free_margin} if account else None,
        "positions": pos_data if positions is not None else None,
        "positions_available": positions is not None,
        "bot_state": controller.state,
        "kill_switch_active": controller.kill_switch,
        "spread_pips": market_data.get_spread_pips(),
        "active_plans": active_plans,
    }


_dist = Path(__file__).resolve().parents[2] / "dashboard/frontend/dist"
if _dist.is_dir():
    async def dashboard_shell():
        return FileResponse(_dist / "index.html", headers={"Cache-Control": "no-store"})

<<<<<<< HEAD
    for page in ("historical-data", "positions", "history", "performance", "backtesting", "journal", "plans", "reports", "strategies", "settings", "notifications"):
=======
    for page in ("historical-data", "positions", "history", "performance", "backtesting", "journal", "plans", "reports", "strategies", "settings"):
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
        app.add_api_route("/" + page, dashboard_shell, methods=["GET"], include_in_schema=False)
    app.mount("/", StaticFiles(directory=_dist, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app, host="127.0.0.1", proxy_headers=False, port=config.dashboard.port
    )