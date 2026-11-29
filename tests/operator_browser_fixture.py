"""Browser acceptance only: run in a disposable project copy, with the inert SDK first on sys.path."""
import os
from pathlib import Path
from types import SimpleNamespace as NS
from datetime import datetime,timedelta,timezone
import sys

def run():
    root=Path(__file__).resolve().parents[1]
    if not (root/".synthetic-operator-qa").is_file() or (root/".git").exists() or (root/".env").exists():
        raise RuntimeError("A marked, disposable test copy is required")
    sys.path[:0]=[str(root/"tests/offline"),str(root)]
    import MetaTrader5
    if Path(MetaTrader5.__file__).resolve()!=root/"tests/offline/MetaTrader5.py":
        raise RuntimeError("Inert SDK required")
    os.environ.update(TRADING_MODE="DEMO",DEMO_MT5_SERVER="SYNTHETIC",DEMO_MT5_LOGIN="12345",DEMO_MT5_PASSWORD="offline",
        DEMO_MT5_PATH="nonexistent",DEMO_TRADING_ENABLED="true",LIVE_TRADING_ENABLED="false",RISK_PERCENT="1",MIN_RISK_REWARD="2")
    from dashboard.backend import main as m
    from src.database_manager import ClosedTrade,OrderRequest,TradePlan
    from src import position_controls as pc
    db=m.db_manager
    db.create_tables()
    now=datetime.now(timezone.utc)
    magic=m.config.trading.magic_number
    account=NS(is_demo=True,server="SYNTHETIC",login=12345,trade_mode="DEMO",currency="USD",balance=1000,equity=1001,free_margin=900,
        company="Synthetic test broker",leverage=100,trade_expert=False,margin_level=1000,trade_allowed=True,margin=100,profit=1)
    pos=dict(ticket=101,identifier=202,type="BUY",volume=.2,symbol="GOLD",magic=magic,price_open=100,price_current=105,
        sl=95,tp=115,profit=1,swap=0,comment="SYNTHETIC",time_open=now-timedelta(hours=1))
    positions=[pos]
    state=dict(remaining_volume=.2,direction="BUY",entry_price=100,initial_risk_distance=5)
    connector=m.mt5_connector
    connector.is_connected=lambda:True
    connector.update_account_info=lambda:True
    connector.get_account_info=lambda:account
    connector.get_positions=lambda:[p.copy() for p in positions]
    pending=[dict(ticket=707,magic=magic,symbol="GOLD",type="BUY_LIMIT",volume=.1,price_open=91,sl=89,tp=96)]
    connector.get_orders=lambda:[o.copy() for o in pending]
    connector._safety_precheck=lambda **kwargs:None
    connector.get_fresh_tick=lambda *a,**kw:dict(bid=105,ask=105.1)
    connector._normalize_volume=lambda n,s:n
    connector._get_raw_symbol_info=lambda s:NS(trade_tick_size=.1)
    manager=m.trade_manager
    manager.get_position_state=lambda t:state if t==101 and positions else None
    manager._get_mt5_position=lambda t:pos.copy() if t==101 and positions else None
    manager._get_database_position=lambda t:t==101 and bool(positions)
    manager._persist_state=lambda t:True
    def update(field,value):
        pos[field]=value
        return NS(success=True,uncertain=False,new_value=value)
    manager._partial_close=lambda t,n,r:update("volume",round(pos["volume"]-n,2))
    manager._modify_sl=lambda t,v,r:update("sl",v)
    connector.modify_position=lambda t,tp:update("tp",tp)
    def trade(ticket):
        return ClosedTrade(environment="demo",symbol="GOLD",magic_number=magic,ticket=ticket,direction="BUY",volume=.1,
            strategy="SYNTHETIC",time_open=now-timedelta(hours=1),time_close=now,price_open=100,price_close=105,
            profit=5,net_profit=4,risk_percent=1,realized_r=.8)
    def close(t,reason):
        assert t==101 and positions
        positions.clear();db.add(trade(t))
        return NS(success=True,uncertain=False)
    m.order_executor.close_position=close
    def cancel(t,reason):
        assert t==707 and pending
        pending.clear()
        with db.get_session() as s:s.query(OrderRequest).filter_by(mt5_ticket=t).one().status="cancelled"
        return NS(success=True)
    m.order_executor.cancel_pending_order=cancel
    agent=NS(_paused=False)
    agent._pause_trading=lambda:setattr(agent,"_paused",True)
    agent._resume_trading=lambda:setattr(agent,"_paused",False)
    agent._request_shutdown=lambda:setattr(agent,"requested_shutdown",True)
    if os.getenv("QA_IDLE")=="1":
        import asyncio
        import src.main
        class InertAgent:
            async def start(self):
                m.trading_controller.register_agent(agent,NS(probe=lambda:NS(ok=True)))
                while not getattr(agent,"requested_shutdown",False):await asyncio.sleep(.1)
                m.trading_controller.unregister_agent()
                return True
            def _request_shutdown(self):agent._request_shutdown()
        src.main.TradingAgent=InertAgent
        os.environ["XAU_OPERATOR_HOST"]="1"
    else:m.trading_controller.register_agent(agent,NS(probe=lambda:NS(ok=True)))
    if not db.query(ClosedTrade):
        db.add(trade(100))
        db.add(OrderRequest(symbol="GOLD",environment="demo",order_type="BUY_LIMIT",magic_number=magic,volume=.1,mt5_ticket=707,status="placed"))
        db.add(TradePlan(symbol="GOLD",environment="demo",strategy="SYNTHETIC",direction="BUY",entry_price=100,sl_price=95,tp_price=115,risk_reward=3,expiry_time=now+timedelta(hours=1)))
    @m.app.get("/__qa")
    def marker():return {"fixture":"inert-sdk-operator-test"}
    # Must precede the SPA catch-all.
    m.app.router.routes.insert(0,m.app.router.routes.pop())
    import uvicorn
    uvicorn.run(m.app,host="127.0.0.1",port=8001)
if __name__=="__main__":run()
