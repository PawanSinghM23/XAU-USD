"""The historical export surface only serves published artefacts to a local operator."""

import asyncio

import httpx


def test_report_authorization_and_exports(monkeypatch, tmp_path):
    from dashboard.backend import main

    root = tmp_path / "published"
    report = root / "study"
    report.mkdir(parents=True)
    for file in ("report.json", "summary.csv", "ledger.csv"):
        (report / file).write_text("verified-fixture")
    (report / "private.txt").write_text("private")
    monkeypatch.setattr(main, "REPLAYS", root)

    async def verify():
        transport = httpx.ASGITransport(app=main.app, client=("127.0.0.1", 12345))
        async with httpx.AsyncClient(
            transport=transport, base_url="http://localhost"
        ) as client:
            for url in (
                "/api/replays",
                "/api/operator-config",
                "/api/replays/study/ledger.csv",
            ):
                assert (await client.get(url)).status_code in (401, 403)
            assert (await client.post("/api/control/revoke_live")).status_code in (
                401,
                403,
            )
            client.headers["Authorization"] = (
                "Bearer " + main.config.dashboard.secret_key
            )
            assert (await client.get("/api/replays")).json() == {"reports": ["study"]}
            assert (
                await client.get("/api/replays/study/ledger.csv")
            ).text == "verified-fixture"
            assert (
                await client.get("/api/replays/study/private.txt")
            ).status_code == 404
            cfg = (await client.get("/api/operator-config")).json()
            assert set(cfg) == {
                "trading",
                "risk",
                "sessions",
                "strategy",
                "management",
                "frames",
            }

    asyncio.run(verify())


def test_manual_trade_attribution_is_not_a_generated_sweep(monkeypatch):
    from dashboard.backend import main
    from types import SimpleNamespace
    import pytest
    from fastapi import HTTPException

    origins = []
    def capture(signal, **kwargs):
        origins.append(signal.strategy.value)
        return SimpleNamespace(success=False, error="test stops at attribution boundary")
    monkeypatch.setattr(main.trading_controller, "submit_manual_trade", capture)
    request = main.TradeRequest(direction="buy", entry_price=100, sl_price=95, tp_price=110)
    asyncio.run(main.execute_trade(request))
    with pytest.raises(HTTPException) as refused:
        asyncio.run(main.execute_trade(request.model_copy(update={"strategy": "mistyped"})))
    assert refused.value.status_code == 400
    assert origins == ["manual"]


from test_execution_lifecycle import rig

def test_weekly_report_respects_dst_and_mode(rig,monkeypatch):
    from dashboard.backend import main
    from src.database_manager import ClosedTrade
    from datetime import datetime
    monkeypatch.setattr(main,"db_manager",rig.db)
    for i,(env,when) in enumerate([("demo","2024-03-11T03:59"),("demo","2024-03-11T04:00"),("live","2024-03-11T03:59")]):
        ts=datetime.fromisoformat(when)
        rig.db.add(ClosedTrade(environment=env,ticket=i+1,time_open=ts,time_close=ts,
                               symbol="GOLD",magic_number=10,direction="BUY",volume=1,price_open=1,price_close=2,
                               profit=10,net_profit=8,commission=-2,swap=0,realized_r=1,risk_percent=1))
    result=asyncio.run(main.closed_report("2024-03-10","weekly","America/New_York"))
    assert (result["count"],result["net"],result["start"],result["end"])==(1,8,"2024-03-04T05:00:00Z","2024-03-11T04:00:00Z")


def test_dashboard_strategy_revisions_and_verified_account(rig,monkeypatch):
    import pytest
    from fastapi import HTTPException
    from dashboard.backend import main
    monkeypatch.setattr(main,"db_manager",rig.db)
    name="displacement_fvg"
    change=main.StrategyUpdate(buy=False,sell=True,revision=0)
    monkeypatch.setattr(main,"_current_account",lambda:None)
    with pytest.raises(HTTPException,match="verified"):
        asyncio.run(main.change_strategy(name,change))
    monkeypatch.setattr(main,"_current_account",lambda:object())
    asyncio.run(main.change_strategy(name,change))
    row=next(r for r in asyncio.run(main.strategy_permissions())["strategies"] if r["name"]==name)
    assert row["buy"] is False and row["sell"] is True and row["revision"]>0
    with pytest.raises(HTTPException,match="refresh"):
        asyncio.run(main.change_strategy(name,change))
