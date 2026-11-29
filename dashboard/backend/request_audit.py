"""Transport receipts for legacy APIs; HTTP completion never certifies a broker fill."""
from datetime import datetime,timezone
import hashlib
from uuid import uuid4

from src.config_loader import config
from src.database_manager import db_manager,OperatorRecord


def tracked(request):
    path=request.url.path
    return ((request.method in {"POST","PATCH","PUT","DELETE"} and not path.startswith("/api/operator/"))
            or (request.method=="GET" and (path.startswith("/api/operator/reports/") or path.endswith("/download"))))


def begin(request,actor):
    key=str(uuid4())
    route=request.scope.get("route")
    pattern=getattr(route,"path",None) or "local-api"
    # Do not record bodies, credentials, query strings, or unbounded caller text.
    stamp=datetime.now(timezone.utc).isoformat()
    with db_manager.get_session() as s:
        s.add(OperatorRecord(id=key,environment=config.trading.mode.lower(),operator=actor,action="api_request",
            target=pattern[:100],fingerprint=hashlib.sha256((request.method+":"+pattern).encode()).hexdigest(),
            requested=stamp,completed=stamp,status="UNKNOWN",result={"method":request.method,"scope":"transport"}))
    request.state.audit_key=key


def finish(key,code):
    with db_manager.get_session() as s:
        row=s.get(OperatorRecord,key)
        row.completed=datetime.now(timezone.utc).isoformat()
        row.status="ACKNOWLEDGED" if code<400 else "REJECTED" if code<500 else "UNKNOWN"
        row.result={**row.result,"http_status":code}
