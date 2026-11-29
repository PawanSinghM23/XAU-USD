"""Authenticated local operations. Broker submission is never a side effect of review."""
from datetime import date, datetime, time, timedelta, timezone
import hashlib
import json
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, text

from src.config_loader import config
from src.dashboard_auth import require_auth,identity
from src.database_manager import ClosedTrade, OrderRequest, TradePlan, OperatorRecord, db_manager

router = APIRouter(prefix="/api/operator", dependencies=[Depends(require_auth)])
Kinds = Literal["trade", "plan", "request", "report", "settings", "strategy"]
MODELS = {"trade": ClosedTrade, "plan": TradePlan, "request": OrderRequest}


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    key: UUID
    kind: Kinds
    target: str = Field(min_length=1, max_length=64)
    action: Literal["note","review","acknowledge","reject","cancel","generate","archive","preferences","volume_cap","profile","view","expire","endorse"]
    note: str = Field(default="", max_length=2000)
    tag: str = Field(default="", max_length=60)
    ids: list[int] = Field(default_factory=list,max_length=500)
    market_session: Literal["","asian","london","new_york","outside"] = ""
    grouping: Literal["daily","session","direction","strategy","drawdown","holding_hours","realized_r","journal_costs"] = "daily"
    related_plan: int | None = Field(None,gt=0)
    related_trade: int | None = Field(None,gt=0)
    start: date | None = None
    end: date | None = None
    strategy: str = Field(default="",max_length=80)
    direction: Literal["BUY","SELL",""] = ""
    overrides: dict[str,int|float] = Field(default_factory=dict,max_length=40)
    max_lots: float | None = Field(None,gt=0,le=10000,allow_inf_nan=False)
    history_rows: int | None = Field(None,ge=1,le=500,strict=True)
    expected_revision: str | None = Field(None,max_length=36)


def clock():
    return datetime.now(timezone.utc).isoformat()


def receipt(row):
    return {k:getattr(row,k) for k in ("id","action","target","operator","requested","completed","status","result")}


def base(session):
    return session.query(OperatorRecord).filter_by(environment=config.trading.mode.lower())


def apply(session, c):
    env = config.trading.mode.lower()
    if c.kind=="settings" and c.action=="view" and c.target=="analysis":
        if not c.note or (c.start and c.end and c.start>c.end):raise ValueError("Name the view and choose a valid date range")
        return {"name":c.note[:80],"filters":{"start":str(c.start or ""),"end":str(c.end or ""),"strategy":c.strategy,"direction":c.direction,"market_session":c.market_session},"grouping":c.grouping}
    if c.action=="profile" and c.kind=="settings" and c.target=="engine":
        from dashboard.backend.main import operator_broker_allowed
        from src.operator_profile import target,validate,values
        if not operator_broker_allowed():raise ValueError("Verified agent and mode authorization required")
        prev=base(session).filter_by(action="profile",target=target(config),status="SUCCEEDED").order_by(OperatorRecord.completed.desc()).first()
        if c.expected_revision!=(prev.id if prev else None):raise ValueError("Profile changed; reload")
        return {"overrides":validate(config.operator_baseline or values(config),c.overrides),"activation":"restart"}
    if c.action=="volume_cap" and ((c.kind=="settings" and c.target=="volume") or
            (c.kind=="strategy" and c.target in config.smc.strategies)):
        from dashboard.backend.main import _current_account
        from src.live_session import armed
        if env not in {"demo","live"} or not _current_account() or (env=="live" and not armed()):
            raise ValueError("Verified trading account and independent LIVE grant where applicable required")
        prev=base(session).filter_by(action="volume_cap",target=c.kind+":"+c.target,status="SUCCEEDED").order_by(OperatorRecord.completed.desc()).first()
        if c.expected_revision!=(prev.id if prev else None):
            raise ValueError("Limit changed; reload before saving")
        return {"max_lots":c.max_lots}
    if c.kind in MODELS:
        if not c.target.isascii() or not c.target.isdecimal() or len(c.target)>18 or str(int(c.target))!=c.target:
            raise ValueError("Invalid journal row")
        model = MODELS[c.kind]
        row = session.query(model).filter_by(id=int(c.target), environment=env).one_or_none()
        if row is None:
            raise ValueError("Record not found in this environment")
        links={}
        for ref,model,label in ((c.related_plan,TradePlan,"plan"),(c.related_trade,ClosedTrade,"trade")):
            if ref is not None:
                linked=session.query(model).filter_by(environment=env,id=ref).one_or_none()
                if linked is None:raise ValueError("Related "+label+" not found")
                links[label]=ref
        if c.kind=="plan" and c.action=="endorse":
            if row.status!="WAITING" or row.expiry_time<=datetime.utcnow():raise ValueError("Only a current waiting plan can be endorsed")
        elif c.kind=="plan" and c.action=="expire":
            if row.status!="WAITING" or row.expiry_time>datetime.utcnow():raise ValueError("Expiry has not been reached or plan is no longer waiting")
            row.status="EXPIRED"
            row.invalidated_reason="Operator confirmed deadline"
        elif c.action in {"reject","cancel"} and c.kind=="plan":
            if row.status!="WAITING" or not c.note:
                raise ValueError("Only a waiting plan can be withdrawn, with a reason")
            row.status="INVALIDATED"
            row.invalidated_reason="Operator "+c.action+": "+c.note
        elif c.action not in {"note","review"} and not (c.action=="acknowledge" and c.kind=="request"):
            raise ValueError("Unsupported operation for this record")
        if c.action=="note" and not c.note:
            raise ValueError("Enter an investigation note")
        return {"note":c.note,"tag":c.tag,"links":links,"record_status":getattr(row,"status",None)}
    if c.kind=="report" and c.action=="generate" and c.target in {"trades","requests"}:
        if not c.ids or len(c.ids)!=len(set(c.ids)) or any(i<=0 or i>=2**63 for i in c.ids):
            raise ValueError("Select unique journal rows")
        trade=c.target=="trades"
        model=ClosedTrade if trade else OrderRequest
        fields=(("id","ticket","symbol","direction","strategy","time_open","time_close","volume","price_open",
                 "price_close","sl","tp","profit","commission","swap","net_profit","realized_r","exit_reason")
                if trade else ("id","mt5_ticket","symbol","timestamp","status","order_type","volume","price","sl","tp","error_code"))
        rows=session.query(model).filter(model.environment==env,model.id.in_(c.ids)).order_by(model.id).all()
        if len(rows)!=len(c.ids):raise ValueError("Selection missing from this environment")
        def encode(v):return v.isoformat()+"Z" if isinstance(v,datetime) else v
        return {"mode":env,"type":c.target,"count":len(rows),"records":[{k:encode(getattr(r,k)) for k in fields} for r in rows]}
    if c.kind=="report" and c.action=="generate" and c.target=="closed":
        if not c.start or not c.end or c.end<c.start or (c.end-c.start).days>3660 or c.end==date.max:
            raise ValueError("Choose a valid UTC period of at most ten years")
        q=session.query(ClosedTrade.strategy,ClosedTrade.direction,func.count(ClosedTrade.id),func.sum(ClosedTrade.net_profit)).filter(
            ClosedTrade.environment==env,ClosedTrade.time_close>=datetime.combine(c.start,time.min),
            ClosedTrade.time_close<datetime.combine(c.end+timedelta(days=1),time.min))
        if c.strategy:q=q.filter(ClosedTrade.strategy==c.strategy)
        if c.direction:q=q.filter(ClosedTrade.direction==c.direction)
        groups=[dict(strategy=s,direction=d,trades=n,net=v) for s,d,n,v in q.group_by(ClosedTrade.strategy,ClosedTrade.direction).order_by(ClosedTrade.strategy,ClosedTrade.direction)]
        return dict(mode=env,start=str(c.start),end=str(c.end),direction=c.direction,strategy=c.strategy,groups=groups,count=sum(g["trades"] for g in groups),net=sum(g["net"] for g in groups))
    if c.kind=="report" and c.action=="archive":
        if not base(session).filter_by(id=c.target,action="generate",status="SUCCEEDED").first():
            raise ValueError("Saved report not found")
        return {"archived_report":c.target}
    if c.kind=="settings" and c.target=="history" and c.action=="preferences" and c.history_rows:
        previous=base(session).filter_by(target="settings:history",status="SUCCEEDED").order_by(OperatorRecord.completed.desc()).first()
        if c.expected_revision!=(previous.id if previous else None):
            raise ValueError("Settings changed. Reload before saving")
        return {"history_rows":c.history_rows}
    raise ValueError("Unsupported operation")


@router.post("/commands")
def execute(command: Command):
    name,role=identity.get()
    if role!="operator" and not (role=="analyst" and command.action in {"note","review","acknowledge","generate","view"}):
        raise HTTPException(403,"This command requires an operator")
    payload=command.model_dump(mode="json",exclude={"key"})
    fingerprint=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
    with db_manager.get_session() as session:
        session.execute(text("BEGIN IMMEDIATE"))
        prior=session.get(OperatorRecord,str(command.key))
        env=config.trading.mode.lower()
        if prior:
            if prior.operator!=identity.get()[0] or prior.environment!=env or prior.fingerprint!=fingerprint:
                raise HTTPException(409,"Command key already used")
            return receipt(prior)
        started=clock()
        try:
            result=apply(session,command)
            status="SUCCEEDED"
        except ValueError as exc:
            status,result="REJECTED",{"reason":str(exc)}
        from src.operator_profile import target as profile_target
        target_key=profile_target(config) if command.action=="profile" else f"{command.kind}:{command.target}"
        row=OperatorRecord(id=str(command.key),environment=env,operator=identity.get()[0],
            action=command.action,target=target_key,requested=started,
            completed=clock(),fingerprint=fingerprint,status=status,result=result)
        session.add(row)
        session.flush()
        return receipt(row)


@router.get("/commands")
def history(target:str|None=Query(None,max_length=100),limit:int=Query(50,ge=1,le=200)):
    with db_manager.get_session() as session:
        q=base(session)
        if target:q=q.filter_by(target=target)
        return [receipt(r) for r in q.order_by(OperatorRecord.completed.desc()).limit(limit)]


<<<<<<< HEAD
class ProfileDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    expected_revision: str | None = Field(None,max_length=36)
    overrides: dict[str,int|float] = Field(max_length=40)


@router.post("/profile/validate")
def preview_profile(draft: ProfileDraft):
    """Validate the same constraints as save, without writing a new revision."""
    from src.operator_profile import validate
    model = profile()
    if identity.get()[1] != "operator" or not model["editable"]:
        raise HTTPException(403,"Verified operator and trading host required")
    if model["revision"] != draft.expected_revision:
        raise HTTPException(409,"Profile changed; reload")
    try:
        proposed = model["defaults"] | validate(model["defaults"],draft.overrides)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    prior = model["defaults"] | model["requested"]
    return {"changes":[{"field":k,"before":prior[k],"after":v,"unit":model["units"][k]}
                       for k,v in proposed.items() if prior[k]!=v]}


=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
@router.get("/profile")
def profile():
    from dashboard.backend.main import operator_broker_allowed
    from src.operator_profile import FIELDS,values,target
    effective=values(config)
    with db_manager.get_session() as s:
        rows=base(s).filter_by(action="profile",target=target(config)).order_by(OperatorRecord.completed.desc()).limit(30).all()
        current=base(s).filter_by(action="profile",target=target(config),status="SUCCEEDED").order_by(OperatorRecord.completed.desc()).first()
        return {"editable":operator_broker_allowed(),"effective":effective,"defaults":config.operator_baseline or effective,
                "units":{k:v[2] for k,v in FIELDS.items()},"direction":{k:v[3] for k,v in FIELDS.items()},
                "requested":current.result["overrides"] if current else {},"revision":current.id if current else None,
                "running_revision":config.operator_revision,"history":[receipt(r) for r in rows]}


@router.get("/limits/{kind}/{target}")
def volume_limit(kind:Literal["strategy","settings"],target:str):
    from dashboard.backend.main import _current_account
    from src.live_session import armed
    if not ((kind=="settings" and target=="volume") or (kind=="strategy" and target in config.smc.strategies)):
        raise HTTPException(404,"Unknown volume limit")
    with db_manager.get_session() as s:
        r=base(s).filter_by(action="volume_cap",target=kind+":"+target,status="SUCCEEDED").order_by(OperatorRecord.completed.desc()).first()
        return {"max_lots":r.result["max_lots"] if r else None,"revision":r.id if r else None,
                "editable":identity.get()[1]=="operator" and config.trading.mode.lower() in {"demo","live"} and bool(_current_account()) and (not config.is_live or armed())}


@router.get("/preferences")
def preferences():
    with db_manager.get_session() as session:
        r=base(session).filter_by(target="settings:history",status="SUCCEEDED").order_by(OperatorRecord.completed.desc()).first()
        return {"history_rows":r.result["history_rows"] if r else 500,"revision":r.id if r else None}


@router.get("/reports")
def reports():
    with db_manager.get_session() as session:
        archived=session.query(OperatorRecord.target).filter_by(environment=config.trading.mode.lower(),action="archive",status="SUCCEEDED")
        rows=base(session).filter_by(action="generate",status="SUCCEEDED").filter(
            ~("report:"+OperatorRecord.id).in_(archived)).order_by(OperatorRecord.completed.desc()).limit(100)
        return [receipt(r) for r in rows]


@router.get("/reports/{report_id}/{fmt}")
def download_report(report_id:UUID,fmt:Literal["json","csv","html","pdf"]):
    from fastapi.responses import Response
    import csv,io,html
    from src.backtesting.pdf import text_pdf
    with db_manager.get_session() as s:
        r=base(s).filter_by(id=str(report_id),status="SUCCEEDED",action="generate").first()
        if not r:raise HTTPException(404,"Report unavailable")
        doc=r.result
    raw=json.dumps(doc,indent=2)
    if fmt=="pdf":body,media=text_pdf(raw),"application/pdf"
    elif fmt=="html":body,media="<!doctype html><meta charset=utf-8><title>Closed trades</title><pre>"+html.escape(raw)+"</pre>","text/html"
    elif fmt=="csv":
        stream=io.StringIO();writer=csv.writer(stream)
        if "records" in doc:
            rows=doc["records"];writer.writerow(list(rows[0]))
            for row in rows:writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v for v in row.values()])
        else:
            writer.writerow(["Strategy","Direction","Closed trades","Net"])
            for g in doc["groups"]:
                name=g["strategy"] or ""
                writer.writerow(["'"+name if name.lstrip().startswith(("=","+","-","@")) else name,g["direction"],g["trades"],g["net"]])
        body,media=stream.getvalue(),"text/csv"
    else:body,media=raw,"application/json"
    return Response(body,media_type=media,headers={"Content-Disposition":f'attachment; filename="closed-{report_id}.{fmt}"'})


class AgentCommand(BaseModel):
    model_config=ConfigDict(extra="forbid")
    key: UUID
    action: Literal["pause","resume","shutdown"]


@router.post("/agent")
def agent_command(c:AgentCommand):
    """Commit an at-most-once intent before entering the external controller."""
    from src.trading_controller import trading_controller
    from src.live_session import armed
    env=config.trading.mode.lower()
    key=str(c.key)
    fingerprint=hashlib.sha256(("agent:"+c.action).encode()).hexdigest()
    with db_manager.get_session() as s:
        s.execute(text("BEGIN IMMEDIATE"))
        prior=s.get(OperatorRecord,key)
        if prior:
            if prior.operator!=identity.get()[0] or prior.environment!=env or prior.fingerprint!=fingerprint:raise HTTPException(409,"Command key already used")
            return receipt(prior)
        stamp=clock()
        r=OperatorRecord(id=key,action=c.action,target="agent",operator=identity.get()[0],environment=env,
            requested=stamp,completed=stamp,status="UNKNOWN",fingerprint=fingerprint,
            result={"reason":"Intent recorded; awaiting controller confirmation. Do not resubmit."})
        s.add(r)
    try:
        if c.action=="resume" and env=="live" and not armed():
            reply={"ok":False,"reason":"Independent LIVE authorization required"}
        else:
            reply=getattr(trading_controller,c.action)()
        status="SUCCEEDED" if reply.get("ok") is True else "REJECTED"
        if status=="SUCCEEDED" and c.action=="shutdown":status,reply="APPROVED",dict(reply,detail="Shutdown requested; process exit is not confirmed.")
    except Exception:
        status,reply="UNKNOWN",{"reason":"Controller interrupted. Inspect agent state before further action."}
    with db_manager.get_session() as s:
        r=s.get(OperatorRecord,key)
        r.status,r.result,r.completed=status,reply,clock()
        return receipt(r)


class CancelPending(BaseModel):
    model_config=ConfigDict(extra="forbid")
    key: UUID
    price: float=Field(gt=0,allow_inf_nan=False)
    volume: float=Field(gt=0,allow_inf_nan=False)


@router.post("/pending/{ticket}/cancel")
def cancel_pending(ticket:int,command:CancelPending):
    from dashboard.backend.main import operator_broker_allowed,mt5_connector,order_executor
    if not 0<ticket<2**63:raise HTTPException(422,"Invalid pending ticket")
    env=config.trading.mode.lower()
    target=f"pending:{ticket}"
    fingerprint=hashlib.sha256(f"{target}:{command.price}:{command.volume}".encode()).hexdigest()
    with db_manager.get_session() as session:
        session.execute(text("BEGIN IMMEDIATE"))
        prior=session.get(OperatorRecord,str(command.key))
        if prior:
            if prior.operator!=identity.get()[0] or prior.environment!=env or prior.fingerprint!=fingerprint:raise HTTPException(409,"Command key already used")
            return receipt(prior)
        unresolved=base(session).filter_by(target=target,status="UNKNOWN").first()
        reason="Another cancellation awaits reconciliation." if unresolved else None
        if not reason and not operator_broker_allowed():reason="Verified agent account and trading permission required"
        if not reason:
            owned=session.query(OrderRequest.id).filter_by(mt5_ticket=ticket,environment=env,magic_number=config.trading.magic_number,symbol=config.trading.symbol).first()
            if not owned:reason="No matching owned journal request"
        stamp=clock()
        record=OperatorRecord(id=str(command.key),environment=env,operator=identity.get()[0],action="cancel_pending",
            requested=stamp,target=target,completed=stamp,fingerprint=fingerprint,status="REJECTED" if reason else "UNKNOWN",
            result={"reason":reason or "Cancellation intent committed; do not retry"})
        session.add(record);session.flush()
        if reason:return receipt(record)
    try:
        orders=mt5_connector.get_orders() if operator_broker_allowed() else None
        current=next((x for x in (orders or []) if x["ticket"]==ticket),None)
        if not current or (current["symbol"],current["magic"],current["price_open"],current["volume"])!=(
                config.trading.symbol,config.trading.magic_number,command.price,command.volume):
            status,result="REJECTED",{"reason":"Ownership, permission or order snapshot changed"}
        else:
            outcome=order_executor.cancel_pending_order(ticket,"OPERATOR")
            status="SUCCEEDED" if outcome.success else "UNKNOWN"
            result={"reason":"Cancellation confirmed by broker history and journal" if outcome.success else "Cancellation not confirmed; reconcile before further action"}
    except Exception:
        status,result="UNKNOWN",{"reason":"Unable to confirm cancellation"}
    with db_manager.get_session() as session:
        record=session.get(OperatorRecord,str(command.key))
        record.status,record.result,record.completed=status,result,clock()
        return receipt(record)


class Launch(BaseModel):
    model_config=ConfigDict(extra="forbid")
    key:UUID


@router.post("/agent/start")
async def launch_agent(command:Launch):
    from dashboard.backend.operator_host import start
    return await start(command.key)


@router.get("/agent")
def agent_status():
    from dashboard.backend.operator_host import enabled
    with db_manager.get_session() as s:
        rows=base(s).filter_by(target="agent").order_by(OperatorRecord.requested.desc()).limit(10)
        return {"start_available":enabled() and identity.get()[1]=="operator","commands":[receipt(r) for r in rows]}


@router.get("/tickets/{ticket}")
def ticket_events(ticket:int):
    from src.database_manager import TradeManagementEvent,ExecutedOrder
    if not 0<ticket<2**63:raise HTTPException(422,"Invalid ticket")
    env=config.trading.mode.lower()
    with db_manager.get_session() as s:
        requests=s.query(OrderRequest).filter_by(environment=env,mt5_ticket=ticket).order_by(OrderRequest.id.desc()).limit(100)
        management=s.query(TradeManagementEvent).filter_by(environment=env,ticket=ticket).order_by(TradeManagementEvent.id.desc()).limit(100)
        closed=s.query(ClosedTrade).filter_by(environment=env,ticket=ticket).order_by(ClosedTrade.id.desc()).limit(100)
        events=[dict(at=r.timestamp.isoformat()+"Z",type="request",id=r.id,state=r.status,price=r.price,volume=r.volume) for r in requests]
        events.extend(dict(at=r.timestamp.isoformat()+"Z",type="management",id=r.id,state=r.event_type,before=r.old_value,after=r.new_value) for r in management)
        events.extend(dict(at=r.time_close.isoformat()+"Z",type="closed trade",id=r.id,state=r.exit_reason,price=r.price_close,net=r.net_profit) for r in closed)
        return {"mode":env,"ticket":ticket,"events":sorted(events,key=lambda r:(r["at"],r["type"],r["id"]))}


@router.get("/strategy/{name}")
def strategy_history(name:str):
    if name not in config.smc.strategies:raise HTTPException(404,"Unknown strategy")
    env=config.trading.mode.lower()
    with db_manager.get_session() as s:
        q=s.query(TradePlan).filter_by(strategy=name,environment=env)
        states=q.with_entities(TradePlan.status,func.count(TradePlan.id)).group_by(TradePlan.status)
        count,net=s.query(func.count(ClosedTrade.id),func.sum(ClosedTrade.net_profit)).filter_by(strategy=name,environment=env).one()
        return {"trades":count,"net":net,"statuses":dict(states.all()),"recent":[dict(id=r.id,at=r.timestamp.isoformat()+"Z",
                    direction=r.direction,status=r.status,reason=r.invalidated_reason or r.reason) for r in q.order_by(TradePlan.id.desc()).limit(50)]}
