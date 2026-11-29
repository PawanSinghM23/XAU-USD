"""Run-local controls can tighten, but cannot relax, deployment limits."""
from dataclasses import replace
from math import isfinite


def defaults(c):
    t,r = c.trading,c.risk
    return dict(min_free_margin_percent=c.portfolio_policy.get("min_free_margin_percent") or 0,
                max_strategy_risk_percent=r.max_risk_percent,
<<<<<<< HEAD
                max_account_drawdown_percent=min(t.max_drawdown_percent,r.max_account_drawdown_percent,r.emergency_drawdown_percent),
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
                max_daily_drawdown_percent=min(t.max_daily_loss_percent,r.daily_loss_limit_percent),max_holding_hours=t.max_holding_hours,max_daily_trades=t.max_daily_trades,
                max_pending_orders=t.max_pending_orders,max_daily_loss_percent=min(t.max_daily_loss_percent,r.daily_loss_limit_percent),
                max_total_open_risk_percent=r.max_total_open_risk_percent,max_spread_pips=c.trade_management.max_spread_pips)


def checked(c, values):
    limits = defaults(c)
    if not isinstance(values,dict) or values.keys()-limits.keys():
        raise ValueError("Unknown replay risk control")
    for k,v in values.items():
        if k=="min_free_margin_percent":
            if type(v) not in (float,int) or not limits[k]<=v<=100: raise ValueError("Invalid minimum margin")
            continue
        if type(v) not in (int,float) or not isfinite(v) or v<=0 or v>limits[k] or (k in ("max_daily_trades","max_pending_orders") and int(v)!=v):
            raise ValueError(f"{k} must be positive and at most {limits[k]}")
    return limits | values


def apply(engine, limits):
    engine.research_limits=limits
    engine.trading_config=replace(engine.trading_config,**{k:limits[k] for k in
        ("max_daily_trades","max_holding_hours","max_daily_loss_percent","max_pending_orders")})
    engine.management=replace(engine.management,max_spread_pips=limits["max_spread_pips"])
<<<<<<< HEAD
    engine.risk_config=replace(engine.risk_config,max_account_drawdown_percent=limits["max_account_drawdown_percent"],max_total_open_risk_percent=limits["max_total_open_risk_percent"])
=======
    engine.risk_config=replace(engine.risk_config,max_total_open_risk_percent=limits["max_total_open_risk_percent"])
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
