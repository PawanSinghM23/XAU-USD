from datetime import datetime,timedelta,timezone
from types import SimpleNamespace as NS
import pytest
from src.mt5_time import query_time,decode,XM_SERVER,XM_ZONE
from tools.rate_consistency import compare
from src.backtesting.engine import BacktestPosition
from src.session_filter import SessionFilter
from test_backtesting_costs import _engine_with_spec

UTC=timezone.utc
ZONES={"rate":XM_ZONE,"tick":XM_ZONE}

@pytest.mark.parametrize("month,offset",[(1,2),(7,3)])
def test_request_profile_is_reversible_and_source_bound(month,offset):
    t=datetime(2026,month,12,10,tzinfo=UTC)
    encoded=query_time(t,"rate",ZONES,server=XM_SERVER)
    assert encoded==t+timedelta(hours=offset)
    assert decode(encoded.timestamp(),"rate",ZONES)==t
    assert query_time(t,"rate",ZONES,server="OTHER")==t
    assert query_time(t,"history_tick",ZONES,server=XM_SERVER)==t
    assert decode(t.timestamp(),"history_tick",ZONES)==t

def test_rate_fold_refused():
    with pytest.raises(ValueError,match="Ambiguous"):
        query_time(datetime(2026,10,25,0,30,tzinfo=UTC),"rate",ZONES,server=XM_SERVER)

def test_method_comparison_fails_on_different_history():
    t=datetime(2026,11,27,14,tzinfo=UTC)
    def pos(symbol,m,i,n):
        anchor=query_time(t,"rate",ZONES,server=XM_SERVER)
        return [dict(time=int(anchor.timestamp())-60*m*j,open=5,close=6,low=4,high=7,tick_volume=20,spread=2) for j in (2,1)]
    sdk=NS(TIMEFRAME_M5=5,TIMEFRAME_M15=15,TIMEFRAME_H1=60,TIMEFRAME_H4=240,copy_rates_from_pos=pos,
           copy_rates_from=lambda s,m,t,n:pos(s,m,1,n),copy_rates_range=lambda s,m,a,b:pos(s,m,1,2))
    assert len(compare(sdk,"GOLD",ZONES,XM_SERVER,t))==4
    sdk.copy_rates_range=lambda s,m,a,b:[r|dict(spread=3) for r in pos(s,m,1,2)]
    with pytest.raises(ValueError,match="range bar 0 spread"):
        compare(sdk,"GOLD",ZONES,XM_SERVER,t)

@pytest.mark.parametrize("side,mid,reason,price",[
    ("BUY",100,"TIME_LIMIT",99.8),("SELL",100,"TIME_LIMIT",100.2),
    ("BUY",90,"SL",89.8),("SELL",90,"TP",95)])
@pytest.mark.parametrize("gap",[0,48])
def test_expiry_observation(side,mid,reason,price,gap):
    e=_engine_with_spec()
    t=datetime(2026,11,27,12,tzinfo=UTC)
    stop,target=(95,105) if side=="BUY" else (105,95)
    pos=BacktestPosition(1,side,100,stop,target,.1,t,0,"fixture",1)
    e.current_state=NS(open_positions=[pos],closed_trades=[],balance=10000,daily_pl=0)
    e.trades=[]
    from src.trade_manager import trade_manager
    assert e.trading_config.max_holding_hours==trade_manager.trading_config.max_holding_hours
    deadline=t+timedelta(hours=e.trading_config.max_holding_hours)
    e._expire_at_open(mid,deadline-timedelta(microseconds=1))
    assert e.current_state.open_positions==[pos]
    when=deadline+timedelta(hours=gap)
    e._expire_at_open(mid,when)
    trade,=e.trades
    assert trade.exit_reason==reason and trade.exit_price==pytest.approx(price)
    assert trade.exit_time==when and not e.current_state.open_positions
    assert trade.costs["commission"]==pytest.approx(1.4)
    assert trade.costs["swap"]!=0
    assert e.current_state.balance==pytest.approx(10000+trade.net_profit)
    assert e.current_state.daily_pl==pytest.approx(trade.net_profit)

@pytest.mark.parametrize("day,h,expected",[(27,8,"asian+london"),(27,9,"london"),(27,13,"london+new_york"),(27,17,"new_york"),(27,0,"asian"),(28,13,"outside")])
def test_session_attribution(day,h,expected):
    assert SessionFilter().category_at(datetime(2026,11,day,h,tzinfo=UTC))==expected

def test_disabled_deadline_and_observed_tick_order():
    import pandas as pd
    e=_engine_with_spec()
    when=pd.Timestamp("2026-11-27T12:00Z")
    idx=pd.DatetimeIndex([when,when+timedelta(seconds=35)])
    ticks=pd.DataFrame({"bid":[100.,101.],"ask":[101.,103.]},index=idx)
    e.ticks=ticks.copy()
    bars=pd.DataFrame({"open":[100.5]},index=idx[:1])
    p=BacktestPosition(1,"BUY",100,90,110,.1,when-timedelta(hours=48)+timedelta(seconds=1),0,"fixture",1)
    e.current_state=NS(open_positions=[p],closed_trades=[],daily_pl=0,balance=10000)
    e.trading_config=NS(max_holding_hours=0)
    e.trades=[]
    e._expire_at_open(103,when+timedelta(days=5))
    assert not e.trades
    e.trading_config.max_holding_hours=48
    for _,t,bar,spread in e._events(bars,0):
        e._cost_config["spread_pips"]=spread
        e._expire_at_open(bar["open"],t)
    assert e.trades[0].exit_time==idx[1] and e.trades[0].exit_price==pytest.approx(100.9)
    pd.testing.assert_frame_equal(ticks,e.ticks)

def test_regional_session_daylight_saving():
    from zoneinfo import ZoneInfo
    scheduler=SessionFilter()
    scheduler.tz=ZoneInfo("America/New_York")
    assert scheduler.category_at(datetime(2026,7,13,12,tzinfo=UTC))=="asian+london"
    assert scheduler.category_at(datetime(2026,1,12,12,tzinfo=UTC))=="asian"

def test_displayed_spread_uses_one_quote(monkeypatch):
    import asyncio
    from dashboard.backend import main
    reads=[]
    def one():
        reads.append(1)
        return dict(bid=2000.25,ask=2000.50)
    monkeypatch.setattr(main.market_data,"get_current_tick",one)
    monkeypatch.setattr(main.mt5_connector,"get_symbol_info",lambda:NS(point=.01,digits=2,name="GOLD",pip_size=.05))
    r=asyncio.run(main.get_market())
    assert len(reads)==1 and r["spread_price"]==.25 and r["spread_pips"]==5
    monkeypatch.setattr(main.mt5_connector,"get_symbol_info",lambda:NS(point=.01,digits=2,name="GOLD"))
    r=asyncio.run(main.get_market())
    assert r["spread_price"]==.25 and r["spread_pips"] is None


def test_operator_limits_are_stricter_and_local():
    from src.backtesting.limits import checked,defaults,apply
    from src.config_loader import config
    e=_engine_with_spec()
    before=defaults(config)
    with pytest.raises(ValueError):
        checked(config,{"max_daily_trades":before["max_daily_trades"]+1})
    apply(e,checked(config,{"max_holding_hours":1}))
    assert e.trading_config.max_holding_hours==1 and defaults(config)==before


def test_native_export_is_read_only_and_end_exclusive():
    from tools.research_download import fetch
    import csv,io
    a=datetime(2026,1,8,12,tzinfo=UTC)
    b=a+timedelta(minutes=1)
    def ticks(symbol,left,right,flags):
        assert (left,right)==(a,b)
        return [dict(time=t.timestamp(),time_msc=t.timestamp()*1000,bid=3000,ask=3001) for t in (a,b)]
    sdk=NS(ACCOUNT_TRADE_MODE_DEMO=0,ACCOUNT_MARGIN_MODE_RETAIL_HEDGING=2,COPY_TICKS_ALL=1,
           account_info=lambda:NS(server=XM_SERVER,login=12,trade_mode=0,margin_mode=2),
           terminal_info=lambda:NS(connected=True,trade_allowed=False),copy_ticks_range=ticks)
    out=io.StringIO()
    fetch(sdk,"GOLD","tick",a,b,XM_SERVER,12,csv.writer(out))
    assert out.getvalue().splitlines()==["time,bid,ask","2026-01-08T12:00:00.000000,3000,3001"]
    with pytest.raises(ValueError):fetch(sdk,"GOLD","tick",a,b,XM_SERVER,13,csv.writer(out))


def test_sampled_recovery_includes_recovery_observation():
    from src.backtesting.metrics import observation_metrics
    start=datetime(2026,1,5,tzinfo=UTC)
    rows=[dict(time=(start+timedelta(hours=h)).isoformat(),equity=v,positions=1) for h,v in [(0,100),(1,95),(3,101)]]
    m=observation_metrics(rows,start,start+timedelta(hours=3),100)
    assert m["sampled_drawdown_duration_hours"]==3 and m["cagr_percent"] is None
<<<<<<< HEAD


def test_replay_account_drawdown_cannot_exceed_emergency_stop():
    from dataclasses import replace
    from types import SimpleNamespace
    import pytest
    from src.config_loader import config
    from src.backtesting.limits import checked, apply
    policy = SimpleNamespace(trading=config.trading, risk=replace(config.risk, emergency_drawdown_percent=1),
        portfolio_policy=config.portfolio_policy, trade_management=config.trade_management)
    with pytest.raises(ValueError, match="max_account_drawdown_percent"):
        checked(policy, {"max_account_drawdown_percent": 2})
    engine = SimpleNamespace(trading_config=policy.trading, risk_config=policy.risk, management=policy.trade_management)
    apply(engine, checked(policy, {"max_account_drawdown_percent": .5}))
    assert engine.risk_config.max_account_drawdown_percent == .5
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
