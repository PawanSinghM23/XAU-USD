import asyncio
import httpx
from dashboard.backend import main, request_audit
from src import operator_sessions as sessions
from src.database_manager import DatabaseManager, DashboardSession


def test_password_session_lifetime_and_permissions(tmp_path,monkeypatch):
    db=DatabaseManager("sqlite:///"+str(tmp_path/"session.db"))
    db.create_tables()
    monkeypatch.setattr(sessions,"db_manager",db)
    monkeypatch.setattr(request_audit,"db_manager",db)
    password="test-only-local-password"
    sessions.set_password("reader","viewer",password)
    async def exercise():
        transport=httpx.ASGITransport(app=main.app,client=("127.0.0.1",6000))
        async with httpx.AsyncClient(transport=transport,base_url="http://localhost") as client:
            async def sign(secret):
                return await client.post("/api/session/login",json={"name":"reader","password":secret})
            assert (await sign("incorrect")).status_code==401
            first=(await sign(password)).json()["session"]
            client.headers["Authorization"]="Bearer "+first
            assert (await client.get("/api/operator-session")).json()["role"]=="viewer"
            assert (await client.post("/api/notifications/test",json={})).status_code==403
            assert (await client.post("/api/session/logout")).status_code==200
            assert (await client.get("/api/operator-session")).status_code==401
            other=(await sign(password)).json()["session"]
            with db.get_session() as s:
                stored=s.query(DashboardSession).one()
                assert stored.digest!=other
                stored.expires=1
            assert sessions.resolve(other) is None
            third=(await sign(password)).json()["session"]
            sessions.set_password("reader","analyst","rotated-test-only-password")
            assert sessions.resolve(third) is None
    asyncio.run(exercise())
