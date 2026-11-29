"""Single-worker replay supervisor. Only operator-installed dataset/profile pairs are accepted."""
from __future__ import annotations

import asyncio
<<<<<<< HEAD
import hashlib
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from uuid import uuid4
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from src.dashboard_auth import require_auth

PROJECT = Path(__file__).resolve().parents[2]
HISTORY = PROJECT / "data/historical"
router = APIRouter(prefix="/api/history", dependencies=[Depends(require_auth)])
_lock = threading.RLock()
_active = None
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
_KEYS = ("start", "validation_start", "split", "end", "initial_balance", "risk_percent",
         "min_risk_reward", "spread_pips", "slippage_pips", "commission_per_lot",
         "cost_stress_multiplier", "execution_delay_seconds")


class ReplayRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    dataset: str = Field(pattern="^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
    strategies: list[str] | None = Field(default=None,min_length=1,max_length=6)
    direction: Literal["BOTH", "BUY", "SELL"] | None = None
    expected_data_sha256: str | None = Field(None,pattern="^[0-9a-f]{64}$")
    start: str | None = Field(default=None,max_length=40)
    validation_start: str | None = Field(default=None,max_length=40)
    split: str | None = Field(default=None,max_length=40)
    end: str | None = Field(default=None,max_length=40)
    initial_balance: float | None = Field(default=None,gt=0)
    risk_percent: float | None = Field(default=None,gt=0,le=100)
    min_risk_reward: float | None = Field(default=None,gt=0)
    spread_pips: float | None = Field(default=None,ge=0)
    slippage_pips: float | None = Field(default=None,ge=0)
    commission_per_lot: float | None = Field(default=None,ge=0)
    cost_stress_multiplier: float | None = Field(default=None,gt=1)
    execution_delay_seconds: float | None = Field(default=None,ge=0)
    linear_margin: dict[str,float] | None = None
    swap_enabled: bool | None = None
    swap_weekday_weights: list[float] | None = Field(None,min_length=7,max_length=7)
    risk_sensitivity: bool = False
    simulation_mode: Literal["both","independent","portfolio"] = "both"
    limits: dict[str,float] = Field(default_factory=dict,max_length=12)
    max_positions: int | None = Field(default=None,ge=1)


def profile(key):
    root = HISTORY / "datasets"
    if not _ID.fullmatch(key) or root.is_symlink():
        raise ValueError("Unknown dataset")
    meta, csv = root / (key+".json"), root / (key+".csv")
    folder = root / key
    if folder.is_symlink():
        raise ValueError("Invalid dataset directory")
    if folder.is_dir():
        meta, csv = folder/"profile.json", folder/"prices.csv"
    if any(p.is_symlink() or not p.is_file() for p in (meta,csv)) or meta.stat().st_size > 65536:
        raise ValueError("Dataset requires a local CSV and reviewed JSON profile")
    settings = json.loads(meta.read_text(encoding="utf8"))
    validate_profile(settings)
    return csv, settings


def validate_profile(settings):
    if not isinstance(settings,dict) or not isinstance(settings.get("dataset"),dict):
        raise ValueError("Invalid dataset profile")
    allowed = set(_KEYS) | {"original_parquet","aggregation_zone","direction","dataset","symbol_spec","swap_enabled","swap_weekday_weights","price_basis",
                            "account_currency","linear_margin","sessions","train_days","fold_days","strategies","risk_sensitivity","max_positions"}
    if "original_parquet" in settings:
        original=settings["original_parquet"]
        if not isinstance(original,dict) or set(original)!={"sha256"} or not isinstance(original["sha256"],str) or not re.fullmatch(r"[0-9a-f]{64}",original["sha256"]):
            raise ValueError("Invalid original Parquet hash")
    spec=settings.get("symbol_spec")
    if not isinstance(spec,dict):raise ValueError("Missing reviewed contract")
    import math
    for key in ("point","tick_size","tick_value","contract_size","volume_min","volume_step","volume_max","margin_per_lot"):
        if type(spec.get(key)) not in (float,int) or not math.isfinite(spec[key]) or spec[key]<=0:raise ValueError("Invalid contract "+key)
    if spec["volume_max"]<spec["volume_min"] or spec.get("name")!=settings["dataset"].get("symbol"):raise ValueError("Inconsistent dataset contract")
    spec_keys = {"name","pip_size","point","digits","tick_size","tick_value","contract_size","volume_min","volume_max",
                 "volume_step","stops_level","freeze_level","margin_per_lot","swap_long","swap_short"}
<<<<<<< HEAD
    if set(settings)-allowed or set(settings["dataset"])-{"symbol","frame","broker","zone","as_of","synthetic","columns"} or set(settings["symbol_spec"])-spec_keys:
=======
    if set(settings)-allowed or set(settings["dataset"])-{"symbol","frame","broker","zone","as_of","synthetic"} or set(settings["symbol_spec"])-spec_keys:
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
        raise ValueError("Unrecognized dataset settings")



@router.get("/datasets")
def datasets():
<<<<<<< HEAD
    from src.config_loader import config
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
    rows = []
    root = HISTORY / "datasets"
    for key in sorted({p.stem for p in root.glob("*.json")} | {p.name for p in root.glob("*") if p.is_dir() and _ID.fullmatch(p.name)}):
        try:
            csv, cfg = profile(key)
            managed = (root/key).is_dir()
            quality = None
            if managed:
                path = root/key/"quality.json"
                if path.is_symlink() or path.stat().st_size > 65536:
                    continue
                quality = json.loads(path.read_text())
<<<<<<< HEAD
            rows.append(dict(id=key,available_strategies=list(config.smc.strategies),bytes=csv.stat().st_size,price_basis=cfg["price_basis"],currency=cfg.get("account_currency"),source=cfg["dataset"]["broker"],zone=cfg["dataset"]["zone"],financing={k:cfg[k] for k in ("linear_margin","swap_enabled","swap_weekday_weights") if k in cfg},spec=cfg["symbol_spec"], strategies=cfg.get("strategies"), managed=managed, quality=quality, symbol=cfg["dataset"]["symbol"], frame=cfg["dataset"]["frame"],
=======
            rows.append(dict(id=key,bytes=csv.stat().st_size,price_basis=cfg["price_basis"],currency=cfg.get("account_currency"),source=cfg["dataset"]["broker"],zone=cfg["dataset"]["zone"],financing={k:cfg[k] for k in ("linear_margin","swap_enabled","swap_weekday_weights") if k in cfg},spec=cfg["symbol_spec"], strategies=cfg.get("strategies"), managed=managed, quality=quality, symbol=cfg["dataset"]["symbol"], frame=cfg["dataset"]["frame"],
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
                             synthetic=cfg["dataset"]["synthetic"], defaults={**{k:cfg[k] for k in _KEYS}, "direction":cfg.get("direction","BOTH")}, max_positions=cfg.get("max_positions"), risk_sensitivity=cfg.get("risk_sensitivity",False)))
        except (OSError,KeyError,TypeError,ValueError):
            continue
    return {"datasets":rows}


<<<<<<< HEAD
def job_status(job):
    """Expose the worker phase without changing the legacy supervisor state."""
    row = {k:job[k] for k in ("id","dataset","state","progress","reason","configuration_sha256") if k in job}
    state = row["state"]
    phase = (row.get("progress") or {}).get("phase")
    row["status"] = (phase if phase in {"QUEUED","VALIDATING","FINALIZING"} else "RUNNING") if state == "running" else {
        "cancelling":"CANCEL_REQUESTED","interrupted":"FAILED"
    }.get(state,state.upper())
    return row


def _save_status(job):
    path = HISTORY / "jobs" / "latest.json"
    row = job_status(job)
=======
def _save_status(job):
    path = HISTORY / "jobs" / "latest.json"
    row = {k:job[k] for k in ("id","dataset","state","progress","reason") if k in job}
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
    _journal(job,row)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(row), encoding="utf8")
    temp.replace(path)


def snapshot():
    global _active
    if _active is None:
        path = HISTORY / "jobs" / "latest.json"
        if not path.exists():
            return {"state":"idle"}
        job = json.loads(path.read_text(encoding="utf8"))
        if job["state"] in ("running","cancelling"):
            # A complete report is published by one atomic directory rename.
            if (HISTORY/"reports"/job["id"]/"report.json").is_file():
                job["state"] = "completed"
            else:
                job.update(state="interrupted",reason="Dashboard stopped before publication; start a new evaluation.")
            _save_status(job)
<<<<<<< HEAD
        return job_status(job)
=======
        return job
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
    job = _active
    if "process" in job:
        code = job["process"].poll()
        tmp = Path(job["scratch"].name)
        try:
            progress = json.loads((tmp/"progress.json").read_text())
            progress.setdefault("phase","RUNNING")
            if job["progress"] != progress:
                job["progress"] = progress
                _save_status(job)
        except (OSError, ValueError):
            pass
        if code is not None:
            try:
                if code == 0 and not job["cancelled"]:
                    dest = HISTORY/"reports"/job["id"]
                    dest.parent.mkdir(exist_ok=True,parents=True)
                    (tmp/"report").rename(dest)
                    job["state"] = "completed"
                else:
                    job["state"] = "cancelled" if job["cancelled"] else "failed"
                    job["reason"] = job["progress"].get("error","Replay worker did not complete")
            except OSError:
                job.update(state="failed",reason="Could not publish replay report")
            finally:
                job.pop("process").stdin.close()
                job.pop("scratch").cleanup()
                _save_status(job)
<<<<<<< HEAD
    return job_status(job)
=======
    return {k:v for k,v in job.items() if k in ("state","id","dataset","progress","reason")}
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8


@router.get("/job")
def status():
    with _lock:
        return snapshot()


@router.post("/job",status_code=202)
def start(request: ReplayRequest):
    global _active
    from src.smc_strategy import StrategyType
    from datetime import datetime
    with _lock:
        if snapshot()["state"] in ("running","cancelling"):
            raise HTTPException(409,"A replay is already active")
        try:
            csv, cfg = profile(request.dataset)
            cfg.update(request.model_dump(exclude={"dataset"},exclude_none=True))
            from src.backtesting.limits import checked
            from src.config_loader import config
            checked(config,cfg["limits"])
            dates = [datetime.fromisoformat(cfg[k]) for k in _KEYS[:4]]
            if any(t.utcoffset() is None for t in dates) or not all(a<b for a,b in zip(dates,dates[1:])):
                raise ValueError
            from src.backtesting.history import MINUTES
            from datetime import timedelta
            quality_path=csv.parent/"quality.json"
            if csv.parent.name==request.dataset and quality_path.is_file():
                meta=json.loads(quality_path.read_text())
                if cfg.get("expected_data_sha256",meta["sha256"])!=meta["sha256"]:raise HTTPException(409,"The dataset version has changed")
                cfg["expected_data_sha256"]=meta["sha256"]
                if dates[0]<datetime.fromisoformat(meta["first_open"]) or dates[-1]>datetime.fromisoformat(meta["last_open"])+timedelta(minutes=MINUTES[meta["timeframe"]]):
                    raise HTTPException(422,"Evaluation period extends outside the completed dataset")
            if cfg["risk_percent"]>config.risk.max_risk_percent or cfg["min_risk_reward"]<config.trading.min_risk_reward:
                raise HTTPException(422,"Risk or minimum reward/risk violates deployment limits")
            selection = cfg.get("strategies",[s.value for s in StrategyType])
            if len(selection)!=len(set(selection)) or set(selection)-{s.value for s in StrategyType}:
                raise ValueError
        except (OSError,KeyError,TypeError,ValueError):
            raise HTTPException(422,"Require a reviewed dataset, valid strategies and four ordered timezone-aware dates")
        scratch_root=HISTORY/"jobs"
        scratch_root.mkdir(parents=True,exist_ok=True)
        scratch=tempfile.TemporaryDirectory(dir=scratch_root)
        tmp=Path(scratch.name)
        try:
            (tmp/"profile.json").write_text(json.dumps(cfg),encoding="utf8")
            env={k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","PATH","TEMP","TMP","LANG","WINDIR","LD_LIBRARY_PATH"}}
            env.update(TRADING_MODE="BACKTEST",LIVE_TRADING_ENABLED="false",DEMO_TRADING_ENABLED="false",
                       PYTHON_DOTENV_DISABLED="1",RISK_PERCENT=str(cfg["risk_percent"]),MIN_RISK_REWARD=str(cfg["min_risk_reward"]))
            child=subprocess.Popen([sys.executable,"-I",str(PROJECT/"tools/replay_worker.py"),str(csv),str(tmp)],
                                   cwd=tmp,env=env,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        except Exception:
            scratch.cleanup()
            raise
        _active=dict(id=uuid4().hex,dataset=request.dataset,state="running",cancelled=False,
<<<<<<< HEAD
                     configuration_sha256=hashlib.sha256(json.dumps(cfg,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
                     process=child,scratch=scratch,progress={"phase":"QUEUED"},configuration=cfg)
        try:
            _save_status(_active)
        except OSError:
            child.kill(); child.wait(); child.stdin.close(); scratch.cleanup(); _active=None
            raise
        threading.Thread(target=_finish,args=(child,),daemon=True).start()
        return snapshot()


def _finish(child):
    while True:
        try:
            child.wait(timeout=1)
            break
        except subprocess.TimeoutExpired:
            with _lock:
                if _active and _active.get("process") is child:snapshot()
    with _lock:
        if _active and _active.get("process") is child:
            snapshot()


@router.delete("/job/{job_id}")
def cancel(job_id:str):
    with _lock:
        current=snapshot()
        if current.get("id")!=job_id or current["state"]!="running":
            raise HTTPException(409,"Job is no longer running")
        _active["cancelled"]=True
        _active["state"]="cancelling"
        _save_status(_active)
        _active["process"].terminate()
        return snapshot()


def shutdown_worker():
    with _lock:
        if _active and "process" in _active:
            _active["cancelled"]=True
            _active["process"].kill()
            _active["process"].wait()
            snapshot()

# New imports use a single atomically published directory; legacy operator
# files stay readable and cannot be deleted by dashboard requests.
_import_lock = threading.Lock()
MAX_IMPORT = 32 * 1024 * 1024


@router.put("/datasets/{key}", status_code=201)
async def import_dataset(key: str, request: Request):
    if not _ID.fullmatch(key):
        raise HTTPException(422, "Invalid dataset ID")
    if not _import_lock.acquire(blocking=False):
        raise HTTPException(409, "An import is in progress")
    try:
        root = HISTORY / "datasets"
        root.mkdir(exist_ok=True, parents=True)
        if root.is_symlink():
            raise HTTPException(409, "Invalid dataset directory")
        if sum(1 for _ in root.iterdir()) >= 128:
            raise HTTPException(409, "Dataset capacity reached")
        if any(p.exists() or p.is_symlink() for p in (root/key, root/(key+".csv"), root/(key+".json"))):
            raise HTTPException(409, "Dataset ID already installed")
        with tempfile.TemporaryDirectory(dir=root, prefix=".import-") as staging:
            folder = Path(staging)/"dataset"
            folder.mkdir()
            # Compact JSON profile on line one; original CSV bytes follow.
            payload = bytearray()
            async for chunk in request.stream():
                if len(payload) + len(chunk) > MAX_IMPORT:
                    raise HTTPException(413, "Import exceeds 32 MiB")
                payload.extend(chunk)
            split = payload.find(b"\n", 0, 65537)
            if split < 0:
                raise ValueError
            cfg = json.loads(payload[:split])
            validate_profile(cfg)
            if type(cfg["dataset"]["synthetic"]) is not bool:
                raise ValueError
            if any(k not in cfg for k in _KEYS) or not {"broker","zone","frame","as_of","symbol"} <= cfg["dataset"].keys():
                raise ValueError
            prices = folder/"prices.csv"
            prices.write_bytes(memoryview(payload)[split+1:])
            from src.backtesting.history import read_bars
            quality = (await asyncio.to_thread(read_bars, prices, **cfg["dataset"])).metadata
            (folder/"quality.json").write_text(json.dumps(quality))
            (folder/"profile.json").write_text(json.dumps(cfg),encoding="utf8")
            folder.rename(root/key)
            return {"id":key, "quality":quality}
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
        raise HTTPException(422, "Invalid dataset or reviewed profile") from exc
    finally:
        _import_lock.release()


@router.delete("/datasets/{key}")
def remove_dataset(key: str):
    with _lock:
        if not _ID.fullmatch(key):
            raise HTTPException(422,"Invalid dataset ID")
        current = snapshot()
        if current.get("dataset")==key and current["state"] in ("running","cancelling"):
            raise HTTPException(409,"Dataset in use")
        folder = HISTORY/"datasets"/key
        if folder.parent.is_symlink() or folder.is_symlink() or not folder.is_dir() or {p.name for p in folder.iterdir()} != {"prices.csv","profile.json","quality.json"}:
            raise HTTPException(409,"Only dashboard imports may be removed")
        with tempfile.TemporaryDirectory(dir=folder.parent,prefix=".delete-") as tmp:
            folder.rename(Path(tmp)/"removed")
        return {"removed":key}


def _connection():
    import sqlite3
    HISTORY.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(HISTORY/"research.sqlite3",timeout=10)
    db.execute("""CREATE TABLE IF NOT EXISTS research_jobs(
        id TEXT PRIMARY KEY, created TEXT NOT NULL, updated TEXT NOT NULL,
        dataset TEXT NOT NULL, configuration TEXT NOT NULL, status TEXT NOT NULL)""")
    from dashboard.backend.research_index import migrate
    migrate(db)
    return db


def _journal(job,row):
    from contextlib import closing
    from datetime import datetime,timezone
    now=datetime.now(timezone.utc).isoformat()
    with closing(_connection()) as db,db:
        db.execute("""INSERT INTO research_jobs VALUES(?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET updated=excluded.updated,status=excluded.status""",
            (job["id"],now,now,job["dataset"],json.dumps(job.get("configuration",{})),json.dumps(row)))

        if row["state"]=="completed":
            from dashboard.backend.research_index import index
            index(db,job["id"],HISTORY/"reports"/job["id"]/"report.json")


@router.get("/jobs/{job}/evaluations/{evaluation}/{kind}")
def events(job:str,evaluation:int,kind:Literal["ledger","observations","decisions"],offset:int=0,limit:int=100):
    from contextlib import closing
    if not 0<=offset or not 1<=limit<=500:raise HTTPException(422,"Invalid page")
    with closing(_connection()) as db:
        if not db.execute("SELECT 1 FROM research_evaluations WHERE job=? AND evaluation=?",(job,evaluation)).fetchone():raise HTTPException(404,"Evaluation not indexed")
        return [json.loads(r[0]) for r in db.execute("SELECT payload FROM research_events WHERE job=? AND evaluation=? AND kind=? ORDER BY sequence LIMIT ? OFFSET ?",(job,evaluation,kind,limit,offset))]


@router.get("/jobs")
def jobs():
    from contextlib import closing
    with _lock:
        snapshot()
        with closing(_connection()) as db:
            return [dict(**json.loads(status),created=created,updated=updated,configuration=json.loads(cfg))
                    for created,updated,cfg,status in db.execute("SELECT created,updated,configuration,status FROM research_jobs ORDER BY created DESC LIMIT 100")]


@router.get("/controls")
def controls():
    from dataclasses import asdict
    from src.backtesting.limits import defaults
    from src.config_loader import config
<<<<<<< HEAD
    return dict(strategies=list(config.smc.strategies),limits=defaults(config),max_positions=config.trading.max_positions,smc=asdict(config.smc))
=======
    return dict(limits=defaults(config),max_positions=config.trading.max_positions,smc=asdict(config.smc))
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8


@router.get("/datasets/{key}/{action}")
def inspect_dataset(key:str,action:Literal["preview","download","validate"]):
    from fastapi.responses import FileResponse
    from src.backtesting.history import read_bars
    import itertools
    try:
        csv,cfg=profile(key)
        if action=="download": return FileResponse(csv,filename=key+".csv",media_type="text/csv")
        if action=="validate": return read_bars(csv,**cfg["dataset"]).metadata
        with csv.open(encoding="utf-8-sig") as f:
            lines=list(itertools.islice((line[:1000] for line in f),11))
        return dict(profile=cfg,lines=lines,bytes=csv.stat().st_size)
    except (ValueError,OSError,KeyError) as exc:
        raise HTTPException(422,"Dataset unavailable or invalid") from exc


@router.patch("/datasets/{key}")
def rename_dataset(key:str,name:str):
    with _import_lock,_lock:
        if not _ID.fullmatch(name): raise HTTPException(422,"Invalid name")
        try: csv,_=profile(key)
        except ValueError: raise HTTPException(404,"Dataset unavailable")
        root=HISTORY/"datasets"
        job=snapshot()
        if csv.parent==root or any(p.exists() for p in [root/name,root/(name+".csv"),root/(name+".json")]) or (job.get("dataset")==key and job["state"] in ("running","cancelling")):
            raise HTTPException(409,"Dataset is in use, unmanaged, or name exists")
        csv.parent.rename(root/name)
        return {"id":name}


_fetch_lock=threading.Lock()

@router.get("/mt5")
def native_export(frame:Literal["m1","m5","m15","m30","h1","h4","tick"],start:str,end:str):
    from datetime import datetime,timedelta,timezone
    from fastapi.responses import Response
    try:
        a,b=map(datetime.fromisoformat,(start,end))
        if any(x.utcoffset() is None for x in (a,b)) or not timedelta(0)<b-a<=timedelta(days=1 if frame=="tick" else 180) or b>datetime.now(timezone.utc):
            raise ValueError
    except ValueError:raise HTTPException(422,"Specify a past UTC interval of up to 180 days (ticks: 1 day)")
    if sys.platform!="win32":raise HTTPException(503,"Read-only retrieval requires the native Windows MT5 terminal")
    if not _fetch_lock.acquire(False):raise HTTPException(409,"A terminal download is already active")
    try:
        proc=subprocess.run([sys.executable,"-I",str(PROJECT/"tools/research_download.py"),frame,a.astimezone(timezone.utc).isoformat(),b.astimezone(timezone.utc).isoformat()],capture_output=True,timeout=120)
        if proc.returncode:
            message=proc.stderr.decode(errors="replace").strip().splitlines()
            last=message[-1] if message else ""
            raise HTTPException(422,last if last.startswith(("No broker history:","Broker history query failed:","Require the configured","Export exceeds","Terminal attachment failed")) else "Check private DEMO terminal settings and XM source profile")
        return Response(proc.stdout,media_type="text/csv")
    except subprocess.TimeoutExpired:raise HTTPException(504,"Broker history download timed out")
    finally:_fetch_lock.release()
