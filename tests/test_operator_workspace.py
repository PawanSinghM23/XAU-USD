from uuid import uuid4
import pytest
from fastapi import HTTPException
from dashboard.backend import operator as op
from src.database_manager import DatabaseManager, TradePlan
from datetime import datetime


@pytest.fixture
def db(tmp_path,monkeypatch):
    m=DatabaseManager("sqlite:///"+str(tmp_path/"journal.db"))
    m.create_tables()
    monkeypatch.setattr(op,"db_manager",m)
    return m


def send(**kw):
    return op.execute(op.Command(**({"key":uuid4()}|kw)))


def test_idempotency_and_revision(db):
    kw=dict(kind="settings",target="history",action="preferences",key=uuid4(),history_rows=35)
    first=send(**kw)
    assert send(**kw)==first and op.preferences()["history_rows"]==35
    with pytest.raises(HTTPException):send(**(kw|{"history_rows":90}))
    assert send(**(kw|{"key":uuid4()}))["status"]=="REJECTED"


def test_reports_and_archive(db):
    r=send(kind="report",action="generate",target="closed",start="2024-01-01",end="2024-02-29")
    assert r["result"]["count"]==0 and op.reports()==[r]
    assert op.download_report(r["id"],"pdf").body.startswith(b"%PDF")
    assert send(kind="report",action="archive",target=r["id"])["status"]=="SUCCEEDED" and not op.reports()


def test_withdraw_requires_waiting_plan(db):
    with db.get_session() as s:
        p=TradePlan(environment=op.config.trading.mode.lower(),symbol="GOLD",direction="BUY",strategy="bos_order_block",entry_price=2000,sl_price=1990,tp_price=2020,risk_reward=2,expiry_time=datetime.utcnow())
        s.add(p);s.flush();target=str(p.id)
    kw=dict(kind="plan",target=target,action="reject",note="Thesis expired")
    assert send(**kw)["status"]=="SUCCEEDED" and send(**kw)["status"]=="REJECTED"
    with db.get_session() as s:assert s.get(TradePlan,int(target)).status=="INVALIDATED"


def test_snapshot_does_not_expose_private_payload_or_cross_mode_rows(db):
    from src.database_manager import OrderRequest
    env=op.config.trading.mode.lower()
    def row(mode):
        return db.add(OrderRequest(symbol="GOLD",environment=mode,magic_number=11,order_type="BUY",volume=.1,request_data={"private":"not-for-export"}))
    visible,foreign=row(env),row("unrelated")
    args=dict(target="requests",kind="report",action="generate")
    assert send(**args,ids=[visible,foreign])["status"]=="REJECTED"
    r=send(**args,ids=[visible])
    assert r["result"]["records"][0]["id"]==visible
    assert b"private" not in op.download_report(r["id"],"json").body
    assert op.download_report(r["id"],"csv").body.startswith(b"id,mt5_ticket,")


def test_unconfirmed_cancel_is_never_replayed(db,monkeypatch):
    from dashboard.backend import main
    from src.database_manager import OrderRequest
    from types import SimpleNamespace as NS
    env=op.config.trading.mode.lower()
    m=op.config.trading.magic_number
    db.add(OrderRequest(symbol="GOLD",environment=env,magic_number=m,order_type="BUY_LIMIT",volume=.1,mt5_ticket=88))
    monkeypatch.setattr(main,"operator_broker_allowed",lambda:True)
    monkeypatch.setattr(main.mt5_connector,"get_orders",lambda:[dict(symbol="GOLD",volume=.1,price_open=91,ticket=88,magic=m)])
    calls=[]
    monkeypatch.setattr(main.order_executor,"cancel_pending_order",lambda *a:calls.append(a) or NS(success=False))
    c=op.CancelPending(key=uuid4(),price=91,volume=.1)
    assert op.cancel_pending(88,c)["status"]=="UNKNOWN"
    assert op.cancel_pending(88,c)["status"]=="UNKNOWN"
    assert op.cancel_pending(88,c.model_copy(update={"key":uuid4()}))["status"]=="REJECTED" and len(calls)==1


def test_engine_profile_restart_and_invalid_limits(db,monkeypatch):
    from src.config_loader import Config
    from src.operator_profile import values
    from dashboard.backend import main
    monkeypatch.setattr(main,"operator_broker_allowed",lambda:True)
    cfg=Config()
    cfg._raw_config["database"]["url"]=db.database_url
    monkeypatch.setattr(op,"config",cfg)
    cap=values(cfg)["positions"]
    args=dict(kind="settings",target="engine",action="profile")
    assert send(**args,overrides={"positions":cap+1})["status"]=="REJECTED"
    saved=send(**args,overrides={"positions":1,"risk_per_trade":0.25})
    assert saved["status"]=="SUCCEEDED" and cfg.trading.max_positions==cap
    from src.operator_profile import restore
    restore(cfg)
    assert cfg.risk.max_open_positions==cfg.trading.max_positions==1
    assert cfg.risk.default_risk_percent==cfg.trading.risk_percent==0.25
    assert cfg.operator_revision==saved["id"] and cfg.operator_baseline["positions"]==cap


def test_named_identities_and_write_roles(db,monkeypatch,tmp_path):
    import asyncio,hashlib,httpx,json
    from dashboard.backend import main
    path=tmp_path/"principals.json"
    path.write_text(json.dumps([dict(name="researcher",role="analyst",sha256=hashlib.sha256(b"test-analyst").hexdigest()),
                               dict(name="observer",role="viewer",sha256=hashlib.sha256(b"test-viewer").hexdigest())]))
    monkeypatch.setenv("DASHBOARD_USERS_FILE",str(path))
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app,client=("127.0.0.1",1234)),base_url="http://localhost") as c:
            c.headers["Authorization"]="Bearer test-viewer"
            assert (await c.get("/api/operator-session")).json()["role"]=="viewer"
            assert (await c.post("/api/operator/commands",json={})).status_code==403
            c.headers["Authorization"]="Bearer test-analyst"
            args=dict(key=str(uuid4()),action="view",kind="settings",target="analysis",note="Research")
            assert (await c.post("/api/operator/commands",json=args)).json()["operator"]=="researcher"
            assert (await c.post("/api/operator/commands",json=args|dict(action="reject",kind="plan",target="1"))).status_code==403
            assert (await c.post("/api/control/resume")).status_code==403
    asyncio.run(run())


def test_demo_launch_rejected_without_authorized_host(db,monkeypatch):
    import asyncio
    from dashboard.backend import operator_host as host
    monkeypatch.setattr(host,"db_manager",db)
    monkeypatch.delenv("XAU_OPERATOR_HOST",raising=False)
    key=uuid4()
    assert asyncio.run(host.start(key))["status"]=="REJECTED"
    assert asyncio.run(host.start(key))["status"]=="REJECTED"


def test_profile_only_tightens_h1_and_keeps_weekend_controls(db,monkeypatch):
    from src.config_loader import Config
    from src.operator_profile import restore,values
    from dashboard.backend import main
    monkeypatch.setattr(main,"operator_broker_allowed",lambda:True)
    cfg=Config()
    cfg._raw_config["database"]["url"]=db.database_url
    monkeypatch.setattr(op,"config",cfg)
    args=dict(kind="settings",target="engine",action="profile")
    assert send(**args,overrides={"h1_bos_order_block":0})["status"]=="REJECTED"
    assert send(**args,overrides={"h1_liquidity_sweep_fvg":1,"london_entries":0,"daily_report":0})["status"]=="SUCCEEDED"
    restore(cfg)
    assert cfg.smc.strategy_alignment["liquidity_sweep_fvg"]["require_h1"] is True
    assert cfg.sessions.london["enabled"] is False and cfg.sessions.weekend_protection is False
    assert cfg.telegram.daily_reports_enabled is False


def test_admission_rechecks_operator_ceiling(db,monkeypatch):
    from src.database_manager import OrderRequest,RiskReservation,TradingSignal,OpeningDenied
    from dashboard.backend import main
    monkeypatch.setattr(main,"_current_account",lambda:True)
    name="displacement_fvg"
    trade=TradingSignal(symbol="GOLD",timeframe="m5",strategy=name,direction="BUY",entry_price=100,sl_price=99,tp_price=102,lot_size=.1,risk_percent=1,risk_reward=2)
    sig=db.add(trade)
    p={"fingerprint":"ceiling-test","volume":.1}
    req=db.add(OrderRequest(symbol="GOLD",signal_id=sig,magic_number=1,order_type="BUY",volume=.1,request_data=p,fingerprint=p["fingerprint"]))
    db.add(RiskReservation(fingerprint=p["fingerprint"],environment="demo",risk_amount=1,equity_at_reservation=100))
    c=send(kind="strategy",target=name,action="volume_cap",max_lots=.05)
    assert c["status"]=="SUCCEEDED"
    with pytest.raises(OpeningDenied,match="ceiling"):db.claim_opening(req,p,.8)
    send(kind="strategy",target=name,action="volume_cap",expected_revision=c["id"],max_lots=.1)
    assert db.claim_opening(req,p,.8)
<<<<<<< HEAD


def test_validate_profile_without_activation(db, monkeypatch):
    from dashboard.backend import main
    monkeypatch.setattr(main, "operator_broker_allowed", lambda: True)
    ceiling = op.profile()["defaults"]["risk_per_trade"]
    preview = op.preview_profile(op.ProfileDraft(overrides={"risk_per_trade":ceiling/2}))
    assert preview["changes"] == [{"field":"risk_per_trade","before":ceiling,"after":ceiling/2,"unit":"%"}]
    assert op.profile()["revision"] is None
    with pytest.raises(HTTPException) as exc:
        op.preview_profile(op.ProfileDraft(overrides={"risk_per_trade":ceiling+1}))
    assert exc.value.status_code == 422


def test_performance_streaks_and_r_use_filtered_closed_trades(db,monkeypatch):
    import asyncio
    from dashboard.backend import main
    from src.database_manager import ClosedTrade
    monkeypatch.setattr(main,"db_manager",db)
    for i,(strategy,pnl) in enumerate([("A",2),("A",1),("A",0),("A",-1),("B",20)]):
        db.add(ClosedTrade(environment=main.config.trading.mode.lower(),symbol="GOLD",magic_number=1,ticket=i+1,
            direction="BUY",volume=1,strategy=strategy,time_open=datetime(2024,1,1,i),
            time_close=datetime(2024,1,1,i+1),price_open=100,price_close=100+pnl,profit=pnl,
            net_profit=pnl,risk_percent=1,realized_r=pnl))
    result=asyncio.run(main.get_performance(strategy="A"))
    assert (result["max_consecutive_wins"],result["max_consecutive_losses"])==(2,1)
    assert result["average_r"]==result["median_r"]==.5
    assert result["average_holding_hours"]==1
    assert result["annual_net_profit"]=={"2024":2}


def test_history_cursor_handles_equal_exit_times(db,monkeypatch):
    import asyncio
    from dashboard.backend import main
    from src.database_manager import ClosedTrade
    monkeypatch.setattr(main,"db_manager",db)
    for ticket in [10,11,12]:
        db.add(ClosedTrade(environment=main.config.trading.mode.lower(),symbol="GOLD",magic_number=1,ticket=ticket,
            direction="BUY",volume=1,time_open=datetime(2024,1,1),time_close=datetime(2024,1,2),
            price_open=100,price_close=101,profit=1,net_profit=.9,commission=-.1,risk_percent=1,realized_r=.9))
    first=asyncio.run(main.get_history(2))
    second=asyncio.run(main.get_history(2,first["next_cursor"]))
    assert [r["ticket"] for r in first["trades"]+second["trades"]]==[12,11,10]
    assert second["next_cursor"] is None
    assert second["trades"][0]["commission"]==-.1
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
