"""Operator management of one tracked hedged position. Never retries broker I/O."""
from hashlib import sha256
import json
import math

from sqlalchemy import text
from src.config_loader import config
from src.broker_grid import snap_price
from src.database_manager import AppSettings, PartialExitIntent, TradeManagementEvent, db_manager
from src.mt5_connector import mt5_connector
from src.trade_manager import trade_manager


def manage(ticket, command):
    env = config.trading.mode.lower()
    if env not in ("demo","live") or mt5_connector._safety_precheck(position=True):
        raise ValueError("Account identity or management permission unavailable")
    p = trade_manager._get_mt5_position(ticket)
    state = trade_manager.get_position_state(ticket)
    if not p or not state or not trade_manager._get_database_position(ticket):
        raise ValueError("Position must be tracked in the current journal and terminal")
    if (p.get("identifier") != command.identifier or p.get("symbol")!=config.trading.symbol
            or p.get("magic")!=config.trading.magic_number or
            (p["volume"],p["sl"],p["tp"])!=(command.volume,command.sl,command.tp) or
            state["remaining_volume"]!=p["volume"]):
        raise ValueError("Position changed; refresh before managing it")
    tick = mt5_connector.get_fresh_tick()
    if not tick:
        raise ValueError("Fresh quote required")
    action,value = command.action, command.value
    if action not in ("partial","sl","tp","break_even","trailing","close"):
        raise ValueError("Unsupported position action")
    if action=="partial" and (value is None or not 0<value<p["volume"] or
            mt5_connector._normalize_volume(value,p["symbol"]) != value):
        raise ValueError("Invalid partial volume")
    if action in ("sl","tp") and (value is None or not math.isfinite(value) or value<=0):
        raise ValueError("A positive protective price is required")
    if action in ("break_even","trailing","close") and value is not None:
        raise ValueError("Automatic management uses configured levels")
    # Bind dedupe to the observed position version, not a browser-generated ID.
    digest=sha256(json.dumps([ticket,command.model_dump()],sort_keys=True,allow_nan=False).encode()).hexdigest()
    key=f"manage:{env}:{digest}"
    lock=f"manage-active:{env}:{ticket}"
    partial_key=(env,ticket,-float(p["volume"]))
    with db_manager.get_session() as session:
        session.execute(text("BEGIN IMMEDIATE"))
        if session.query(AppSettings.id).filter(AppSettings.key.in_([key,lock])).first():
            raise ValueError("Duplicate or unresolved position action")
        if action=="partial":
            from sqlalchemy.dialects.sqlite import insert
            claimed=session.execute(insert(PartialExitIntent).values(environment=env,ticket=ticket,
                    target_r=partial_key[2],status="pending").on_conflict_do_nothing()).rowcount
            if claimed!=1:
                raise ValueError("Partial exit already claimed or unresolved")
        session.add_all([AppSettings(key=key,value="pending"),AppSettings(key=lock,value=digest)])
        session.add(TradeManagementEvent(environment=env,ticket=ticket,event_type="OPERATOR_INTENT",
                    details={"request":digest,"command":command.model_dump()}))
    # A crash after claim leaves the lock for independent reconciliation.
    price=tick["bid" if p["type"]=="BUY" else "ask"]
    if action=="close":
        from src.order_executor import order_executor
        result=order_executor.close_position(ticket,"OPERATOR_CLOSE")
    elif action=="partial":
        result=trade_manager._partial_close(ticket,value,"operator_partial")
    elif action=="break_even":
        result=trade_manager.check_break_even(ticket,price)
    elif action=="trailing":
        result=trade_manager.check_trailing_stop(ticket,price)
    elif action=="sl":
        result=trade_manager._modify_sl(ticket,value,"operator_tighten")
    elif action=="tp":
        result=mt5_connector.modify_position(ticket,tp=value)
    else:
        raise ValueError("Unsupported position action")
    success=bool(result and result.success)
    uncertain=bool(result and result.uncertain)
    if success and action=="close":
        from src.database_manager import ClosedTrade
        positions=mt5_connector.get_positions()
        with db_manager.get_session() as session:
            closed=session.query(ClosedTrade.id).filter_by(environment=env,ticket=ticket).first()
        uncertain = positions is None or any(x["ticket"]==ticket or x.get("identifier")==command.identifier for x in positions) or not closed
    elif success:
        observed=trade_manager._get_mt5_position(ticket)
        if not observed or observed.get("identifier")!=command.identifier:
            uncertain=True
        elif action=="partial":
            uncertain = not math.isclose(observed["volume"],result.new_value,rel_tol=0,abs_tol=1e-9)
        else:
            field = "tp" if action=="tp" else "sl"
            spec = mt5_connector._get_raw_symbol_info(p["symbol"])
            expected = snap_price(value if action=="tp" else result.new_value,spec.trade_tick_size,
                                  up=(p["type"]=="BUY") == (field=="sl"))
            uncertain = observed[field] != expected
        if not uncertain:
            state.update(current_sl=observed["sl"],current_tp=observed["tp"],remaining_volume=observed["volume"])
            uncertain=not trade_manager._persist_state(ticket)
    status="unresolved" if uncertain else "completed" if success else "declined"
    with db_manager.get_session() as session:
        marker=session.query(AppSettings).filter_by(key=key).one()
        if status=="declined":
            session.delete(marker)
        else:
            marker.value=status
        if not uncertain:
            session.delete(session.query(AppSettings).filter_by(key=lock).one())
            if action=="partial":
                intent=session.get(PartialExitIntent,partial_key)
                if success:
                    intent.status="done"
                else:
                    session.delete(intent)
        session.add(TradeManagementEvent(environment=env,ticket=ticket,event_type="OPERATOR_RESULT",
                                        details={"request":digest,"status":status}))
    return {"status":status,"success":status=="completed"}
