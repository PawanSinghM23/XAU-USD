"""Operator-triggered delivery checks. Never retry an uncertain submission."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from dashboard.backend.operator import base, clock, receipt
from src.config_loader import config
from src.dashboard_auth import identity, require_auth
from src.database_manager import OperatorRecord, db_manager
from src.telegram_bot import telegram_bot

router = APIRouter(prefix="/api/notifications", dependencies=[Depends(require_auth)])


class DeliveryCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: UUID


@router.get("")
def health():
    with db_manager.get_session() as session:
        rows = base(session).filter(OperatorRecord.action.in_(("notification","test_notification"))).order_by(OperatorRecord.requested.desc()).limit(100)
        return {"polling":telegram_bot.polling_health(), "daily_reports":config.telegram.daily_reports_enabled,
                "checks":[receipt(r) for r in rows]}


@router.post("/test")
async def test_delivery(request: DeliveryCheck):
    actor, role = identity.get()
    if role != "operator":
        raise HTTPException(403, "Operator permission required")
    key = str(request.key)
    env = config.trading.mode.lower()
    with db_manager.get_session() as session:
        session.execute(text("BEGIN IMMEDIATE"))
        prior = session.get(OperatorRecord, key)
        if prior:
            if (prior.environment, prior.operator, prior.action) != (env, actor, "test_notification"):
                raise HTTPException(409, "Command key already used")
            return receipt(prior)
        stamp = clock()
        # A crash after submission leaves UNKNOWN; never send again for this key.
        session.add(OperatorRecord(id=key, environment=env, operator=actor, action="test_notification",
            target="notifications:test", requested=stamp, completed=stamp, status="UNKNOWN",
            fingerprint="test_notification", result={"reason":"Delivery not yet confirmed"}))
    try:
        status = await telegram_bot.delivery_check()
    except Exception:
        status = "UNKNOWN"
    with db_manager.get_session() as session:
        row = session.get(OperatorRecord, key)
        row.status, row.completed = status, clock()
        row.result = {"reason":{"ACKNOWLEDGED":"Telegram accepted the message","REJECTED":"Telegram unavailable or access refused",
            "UNKNOWN":"Delivery could not be confirmed"}[status]}
        return receipt(row)
