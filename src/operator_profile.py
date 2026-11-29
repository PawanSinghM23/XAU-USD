"""Apply validated account-specific operator settings before engine construction."""
import hashlib
import json
import math
from pathlib import Path
import sqlite3
from contextlib import closing

# property, attribute(s) written in resolved YAML, units, stricter direction
FIELDS={
 "quote_age":("data.max_tick_age_seconds",("data.max_tick_age_seconds",),"seconds","down"),
 "candle_age":("data.max_candle_age_bars",("data.max_candle_age_bars",),"bars","down"),
 "slippage":("trade_management.max_slippage_pips",("trade_management.max_slippage_pips",),"pips","down"),
 "daily_report":("telegram.daily_reports_enabled",("telegram.daily_reports_enabled",),"toggle","down"),
 "risk_per_trade":("risk.default_risk_percent",("trading.risk_percent","risk.default_risk_percent","risk.{mode}_default_risk_percent"),"%","down"),
 "minimum_rr":("risk.min_risk_reward",("risk.min_risk_reward","trading.min_risk_reward"),"R","up"),
 "positions":("trading.max_positions",("trading.max_positions","risk.max_open_positions"),"positions","down"),
 "daily_trades":("trading.max_daily_trades",("trading.max_daily_trades",),"trades","down"),
 "pending":("trading.max_pending_orders",("trading.max_pending_orders",),"orders","down"),
 "daily_loss":("risk.daily_loss_limit_percent",("risk.daily_loss_limit_percent","trading.max_daily_loss_percent"),"%","down"),
 "drawdown":("risk.max_account_drawdown_percent",("risk.max_account_drawdown_percent","trading.max_drawdown_percent"),"%","down"),
 "aggregate_risk":("risk.max_total_open_risk_percent",("risk.max_total_open_risk_percent",),"%","down"),
 "max_spread":("trade_management.max_spread_pips",("trade_management.max_spread_pips",),"pips","down"),
 "fvg_minimum":("smc.fvg_min_size_pips",("smc.fvg_min_size_pips",),"pips","up"),
 "displacement_minimum":("smc.displacement_min_body_pips",("smc.displacement_min_body_pips",),"pips","up"),
}

for session in ("asian","london","new_york"):
    path=f"sessions.{session}.enabled"
    FIELDS[session+"_entries"]=(path,(path,),"toggle","down")
for strategy in ("liquidity_sweep_fvg","liquidity_sweep_choch","bos_order_block","choch_order_block","displacement_fvg","liquidity_sweep_ob_fvg"):
    FIELDS["h1_"+strategy]=(f"smc.strategy_alignment.{strategy}.require_h1",(f"smc.strategy_alignment.{strategy}.require_h1",),"toggle","up")

def target(cfg):
    if cfg.trading.mode=="BACKTEST":return "profile:research"
    a=cfg.mt5
    identity=[cfg.trading.mode,a.login,a.server,cfg.trading.magic_number,cfg.trading.symbol]
    return "profile:"+hashlib.sha256(json.dumps(identity).encode()).hexdigest()

def values(cfg):
    def get(path):
        val=cfg
        for key in path.split("."):
            val=val[key] if isinstance(val,dict) else getattr(val,key)
        return int(val) if type(val)==bool else val
    result={k:get(spec[0]) for k,spec in FIELDS.items()}
    result.update(risk_per_trade=min(result["risk_per_trade"],cfg.trading.risk_percent,cfg.risk.max_risk_percent),
        minimum_rr=max(result["minimum_rr"],cfg.trading.min_risk_reward),
        positions=min(result["positions"],cfg.risk.max_open_positions),
        daily_loss=min(result["daily_loss"],cfg.trading.max_daily_loss_percent),
        drawdown=min(result["drawdown"],cfg.trading.max_drawdown_percent))
    return result

def validate(base,overrides):
    if not isinstance(overrides,dict) or set(overrides)-FIELDS.keys():raise ValueError("Unrecognized profile field")
    for k,v in overrides.items():
        if type(v) not in (int,float) or not math.isfinite(v) or not (0<=v<=1 and type(v)==int if FIELDS[k][2]=="toggle" else 0<v<=100000):
            raise ValueError(f"{k}: enter a finite positive value")
        if k in {"daily_trades","positions","pending","candle_age"} and type(v)!=int:raise ValueError(f"{k}: whole number required")
        if (v>base[k] if FIELDS[k][3]=="down" else v<base[k]):raise ValueError(f"{k}: outside reviewed limit {base[k]}")
    return overrides

def restore(cfg):
    cfg.operator_baseline=None
    cfg.operator_revision=None
    if cfg.trading.mode not in {"DEMO","LIVE"}:return
    url=cfg.database.url
    if not url.startswith("sqlite:///") or url.endswith(":memory:"):return
    path=Path(url.removeprefix("sqlite:///")).resolve()
    if not path.exists():return
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='operator_records'").fetchone():return
        row=db.execute("SELECT id,result FROM operator_records WHERE environment=? AND target=? AND action='profile' AND status='SUCCEEDED' ORDER BY completed DESC LIMIT 1",(cfg.trading.mode.lower(),target(cfg))).fetchone()
    if row:
        cfg.operator_baseline=values(cfg)
        settings=validate(cfg.operator_baseline,json.loads(row[1])["overrides"])
        for key,value in settings.items():
            for dest in FIELDS[key][1]:
                *parts,name=dest.format(mode=cfg.trading.mode.lower()).split(".")
                section=cfg._raw_config
                for part in parts:section=section.setdefault(part,{})
                section[name]=bool(value) if FIELDS[key][2]=="toggle" else value
        cfg.operator_revision=row[0]
