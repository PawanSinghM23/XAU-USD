"""Searchable SQLite projections; immutable files retain exact source reports."""
import json


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS research_evaluations(
        job TEXT NOT NULL REFERENCES research_jobs(id), evaluation INTEGER NOT NULL,
        label TEXT NOT NULL, strategies TEXT NOT NULL, metrics TEXT NOT NULL,
        PRIMARY KEY(job,evaluation))""")
    db.execute("""CREATE TABLE IF NOT EXISTS research_events(
        job TEXT NOT NULL, evaluation INTEGER NOT NULL, kind TEXT NOT NULL,
        sequence INTEGER NOT NULL, payload TEXT NOT NULL,
        PRIMARY KEY(job,evaluation,kind,sequence),
        FOREIGN KEY(job,evaluation) REFERENCES research_evaluations(job,evaluation))""")


def index(db,job,path):
    if db.execute("SELECT 1 FROM research_evaluations WHERE job=? LIMIT 1",(job,)).fetchone():return
    for i,r in enumerate(json.loads(path.read_bytes())["runs"]):
        db.execute("INSERT INTO research_evaluations VALUES(?,?,?,?,?)",(job,i,r["label"],json.dumps(r["strategies"]),json.dumps(r["metrics"])))
        for k in ("ledger","observations","decisions"):
            db.executemany("INSERT INTO research_events VALUES(?,?,?,?,?)",((job,i,k,j,json.dumps(v)) for j,v in enumerate(r.get(k,[]))))
