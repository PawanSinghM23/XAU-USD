import asyncio
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from telegram.error import NetworkError

from dashboard.backend import notifications as api
from src.database_manager import DatabaseManager


def test_delivery_receipt_and_idempotency(tmp_path, monkeypatch):
    db = DatabaseManager("sqlite:///"+str(tmp_path/"qa.db"))
    db.create_tables()
    monkeypatch.setattr(api, "db_manager", db)
    send = AsyncMock(side_effect=NetworkError("unconfirmed"))
    monkeypatch.setattr(api.telegram_bot, "_bot", type("Fake", (), {"send_message":send})())
    monkeypatch.setattr(api.telegram_bot, "chat_id", 123)
    key = api.DeliveryCheck(key=uuid4())
    first = asyncio.run(api.test_delivery(key))
    assert first["status"] == "UNKNOWN"
    assert asyncio.run(api.test_delivery(key)) == first
    send.assert_awaited_once()
    send.side_effect = None
    assert asyncio.run(api.test_delivery(api.DeliveryCheck(key=uuid4())))["status"] == "ACKNOWLEDGED"
    assert len(api.health()["checks"]) == 2
    token = api.identity.set(("reader", "viewer"))
    try:
        with pytest.raises(HTTPException) as exc:
            asyncio.run(api.test_delivery(api.DeliveryCheck(key=uuid4())))
        assert exc.value.status_code == 403
        assert send.await_count == 2
    finally:
        api.identity.reset(token)
