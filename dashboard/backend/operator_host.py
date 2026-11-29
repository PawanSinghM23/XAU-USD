"""One explicitly enabled DEMO agent per interactive host; never launches LIVE."""
import asyncio
import hashlib
import os

from sqlalchemy import text
from dashboard.backend.operator import clock,receipt
from src.config_loader import config
from src.dashboard_auth import identity
from src.database_manager import OperatorRecord,db_manager
from src.trading_controller import trading_controller

_agent=None
_task=None


def enabled():
    return os.environ.get("XAU_OPERATOR_HOST")=="1" and config.is_demo and config.demo_trading_enabled


def record(key,status,result):
    with db_manager.get_session() as s:
        r=s.get(OperatorRecord,key)
        r.status,r.result,r.completed=status,result,clock()


async def monitor(agent,key):
    task=asyncio.create_task(agent.start())
    started=False
    try:
        while not task.done():
            if not started and trading_controller.status().agent_registered:
                record(key,"SUCCEEDED",{"detail":"Trading agent registered; entries remain subject to the gate"})
                started=True
            await asyncio.wait({task},timeout=.25)
        result=await task
        if not started:record(key,"FAILED",{"reason":"Agent exited before registration. Inspect host logs."})
        return result
    except Exception:
        if not started:record(key,"FAILED",{"reason":"Agent startup failed. Inspect host logs."})
    finally:
        if not task.done():
            agent._request_shutdown()
            await task


async def start(key):
    global _agent,_task
    from fastapi import HTTPException
    key=str(key);env=config.trading.mode.lower()
    fingerprint=hashlib.sha256(b"agent:start").hexdigest()
    with db_manager.get_session() as s:
        s.execute(text("BEGIN IMMEDIATE"))
        prior=s.get(OperatorRecord,key)
        if prior:
            if prior.operator!=identity.get()[0] or prior.environment!=env or prior.fingerprint!=fingerprint:raise HTTPException(409,"Command key already used")
            return receipt(prior)
        allowed=enabled() and not trading_controller.status().agent_registered and (_task is None or _task.done())
        r=OperatorRecord(id=key,environment=env,operator=identity.get()[0],target="agent",action="start",fingerprint=fingerprint,
            requested=clock(),completed=clock(),status="QUEUED" if allowed else "REJECTED",result={"detail":"Awaiting agent registration"} if allowed else {"reason":"Requires an idle, independently enabled DEMO operator host"})
        s.add(r);s.flush();reply=receipt(r)
    if allowed:
        try:
            from src.main import TradingAgent
            _agent=TradingAgent()
            _task=asyncio.create_task(monitor(_agent,key))
        except Exception:
            record(key,"FAILED",{"reason":"Could not initialize trading agent"})
            with db_manager.get_session() as s:return receipt(s.get(OperatorRecord,key))
    return reply


async def stop():
    if _task and not _task.done():
        _agent._request_shutdown()
        await _task
