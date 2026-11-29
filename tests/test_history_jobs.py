import asyncio
import json
from pathlib import Path
import time
<<<<<<< HEAD
import pytest
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
import httpx
import pandas as pd
from test_history_replay import source


<<<<<<< HEAD
def test_job_validates_then_publishes_real_isolated_report(tmp_path,monkeypatch,audit_db):
=======
def test_job_validates_then_publishes_real_isolated_report(tmp_path,monkeypatch):
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
    from dashboard.backend import main,replay_jobs
    monkeypatch.setattr(replay_jobs,"HISTORY",tmp_path)
    monkeypatch.setattr(main,"REPLAYS",tmp_path/"reports")
    monkeypatch.setattr(replay_jobs,"_active",None)
    datasets=tmp_path/"datasets"
    datasets.mkdir()
    cfg=json.loads(Path("config/replay.synthetic.json").read_text())
    (datasets/"sample.json").write_text(json.dumps(cfg))
    source(tmp_path,pd.date_range("2023-12-10","2024-01-02 11:55",freq="5min")).rename(datasets/"sample.csv")
    async def exercise():
        transport=httpx.ASGITransport(app=main.app,client=("127.0.0.1",12345))
        async with httpx.AsyncClient(transport=transport,base_url="http://localhost") as client:
            request=dict(dataset="sample",strategies=["bos_order_block"],risk_sensitivity=True,max_positions=1)
            assert (await client.post("/api/history/job",json=request)).status_code in (401,403)
            client.headers["Authorization"]="Bearer "+main.config.dashboard.secret_key
            assert (await client.get("/api/history/datasets")).json()["datasets"][0]["symbol"]=="GOLD"
            for bad in ({"dataset":"../sample"},{"dataset":"missing"},{"strategies":["imaginary"]},{"split":cfg["start"]}):
                assert (await client.post("/api/history/job",json=request|bad)).status_code==422
            resp=await client.post("/api/history/job",json=request)
            assert resp.status_code==202,resp.text
            ident=resp.json()["id"]
            assert (await client.post("/api/history/job",json=request)).status_code==409
            assert (await client.delete("/api/history/job/"+ident)).status_code==200
            async def finish():
                deadline=time.monotonic()+100
                while time.monotonic()<deadline:
                    state=(await client.get("/api/history/job")).json()
                    if state["state"] not in ("running","cancelling"):
                        return state
                    await asyncio.sleep(.2)
                raise AssertionError("Worker timed out")
            assert (await finish())["state"]=="cancelled"
            assert not (tmp_path/"reports"/ident).exists()
            assert (await client.post("/api/history/job",json=request)).status_code==202
            final=await finish()
            assert final["state"]=="completed",final
            report=(await client.get('/api/replays/'+final['id']+'/report.json')).json()
            assert report["data"]["synthetic"] and report["release_sha256"]
            assert any(r["label"]=="half-risk-development" and r["assumptions"]["simulation_risk_percent"]==0.5 for r in report["runs"])
            assert all(r["strategies"]==["bos_order_block"] and r["final_balance"]==10000 for r in report["runs"])
    try:
        asyncio.run(exercise())
    finally:
        replay_jobs.shutdown_worker()


def test_replay_rejects_unexpected_private_profile_fields(tmp_path,monkeypatch):
    import pytest
    from dashboard.backend import replay_jobs
    monkeypatch.setattr(replay_jobs,"HISTORY",tmp_path)
    pair=tmp_path/"datasets";pair.mkdir()
    cfg=json.loads(Path("config/replay.synthetic.json").read_text())
    cfg["unrelated_private_setting"]="excluded"
    (pair/"reviewed.csv").write_text("data")
    (pair/"reviewed.json").write_text(json.dumps(cfg))
    with pytest.raises(ValueError,match="Unrecognized"):
        replay_jobs.profile("reviewed")
    assert not replay_jobs.datasets()["datasets"]


<<<<<<< HEAD
def test_managed_dataset_roundtrip(tmp_path,monkeypatch,audit_db):
=======
def test_managed_dataset_roundtrip(tmp_path,monkeypatch):
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
    from dashboard.backend import main,replay_jobs
    monkeypatch.setattr(replay_jobs,"HISTORY",tmp_path)
    cfg=json.loads(Path("config/replay.synthetic.json").read_text())
    raw=source(tmp_path,pd.date_range("2024-01-01", periods=4,freq="5min")).read_bytes()
    body=json.dumps(cfg).encode()+b"\n"+raw
    async def exercise():
        transport=httpx.ASGITransport(app=main.app,client=("127.0.0.1",12345))
        async with httpx.AsyncClient(transport=transport,base_url="http://localhost") as client:
            url="/api/history/datasets/version1"
            assert (await client.put(url,content=body)).status_code in (401,403)
            client.headers["Authorization"]="Bearer "+main.config.dashboard.secret_key
            assert (await client.put(url,content=b"{}\ninvalid")).status_code==422
            r=await client.put(url,content=body)
            assert r.status_code==201,r.text
            assert r.json()["quality"]["closed"]==4
            assert (await client.put(url,content=body)).status_code==409
            assert replay_jobs.profile("version1")[0].read_bytes()==raw
            assert (await client.delete(url)).status_code==200
            assert not replay_jobs.datasets()["datasets"]
    asyncio.run(exercise())


def test_recovered_job_is_interrupted_without_publication(tmp_path,monkeypatch):
    from dashboard.backend import replay_jobs
    monkeypatch.setattr(replay_jobs,"HISTORY",tmp_path)
    monkeypatch.setattr(replay_jobs,"_active",None)
    (tmp_path/"jobs").mkdir()
    replay_jobs._save_status(dict(id="study01",dataset="sample",state="running"))
    assert replay_jobs.status()["state"]=="interrupted"
    assert json.loads((tmp_path/"jobs/latest.json").read_text())["state"]=="interrupted"


def test_immutable_job_index_and_paginated_audit(tmp_path,monkeypatch):
    from dashboard.backend import replay_jobs as jobs
    monkeypatch.setattr(jobs,"HISTORY",tmp_path)
    (tmp_path/"jobs").mkdir(); folder=tmp_path/"reports"/"id";folder.mkdir(parents=True)
    row=dict(id="id",state="running",dataset="verified",configuration={"limits":{"max_holding_hours":1}})
    jobs._save_status(row)
    (folder/"report.json").write_text(json.dumps({"runs":[{"label":"holdout","strategies":["bos_order_block"],
        "metrics":{"net_profit":0},"decisions":[{"state":"INVALIDATED"}]}]}))
    jobs._save_status(row|dict(state="completed",configuration={}))
    assert jobs.events("id",0,"decisions")==[{"state":"INVALIDATED"}]
    assert jobs.jobs()[0]["configuration"]==row["configuration"]
<<<<<<< HEAD


def test_worker_phase_cannot_override_terminal_outcome():
    from dashboard.backend.replay_jobs import job_status
    for state, phase, expected in [
        ("running","VALIDATING","VALIDATING"),("running","FINALIZING","FINALIZING"),
        ("cancelling","RUNNING","CANCEL_REQUESTED"),("interrupted","FINALIZING","FAILED"),
        ("completed","RUNNING","COMPLETED")]:
        assert job_status({"state":state,"progress":{"phase":phase}})["status"] == expected
=======
>>>>>>> b614b6cb03f88feb350167c91a34dfa10e717dc8
