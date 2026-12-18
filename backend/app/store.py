import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

from .models import Brief


def now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def database():
    path = Path(os.getenv("ADOPLE_DB", "data/adople.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init():
    with database() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS campaigns(
                id TEXT PRIMARY KEY, created TEXT NOT NULL, data TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS optouts(
                address TEXT PRIMARY KEY, created TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS leads(
                id TEXT PRIMARY KEY, created TEXT NOT NULL, updated TEXT NOT NULL, data TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS leads_created_idx ON leads(created);
            CREATE INDEX IF NOT EXISTS leads_updated_idx ON leads(updated);
            CREATE TABLE IF NOT EXISTS jobs(
                id TEXT PRIMARY KEY, campaign_id TEXT NOT NULL UNIQUE, state TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0, error TEXT NOT NULL DEFAULT '',
                created TEXT NOT NULL, updated TEXT NOT NULL,
                FOREIGN KEY(campaign_id) REFERENCES campaigns(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS jobs_state_idx ON jobs(state,updated);
            CREATE TABLE IF NOT EXISTS integration_config(
                provider TEXT PRIMARY KEY, data TEXT NOT NULL, updated TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS analytics_events(
                id TEXT PRIMARY KEY, event TEXT NOT NULL, campaign_id TEXT NOT NULL DEFAULT '',
                lead_id TEXT NOT NULL DEFAULT '', source TEXT NOT NULL, occurred TEXT NOT NULL,
                data TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS analytics_event_time_idx ON analytics_events(occurred,event);
            CREATE INDEX IF NOT EXISTS analytics_campaign_idx ON analytics_events(campaign_id,occurred);
        """)
        for (data,) in db.execute("SELECT data FROM campaigns").fetchall():
            run = json.loads(data)
            if run["status"] == "running":
                run.update(
                    status="failed", error="Run interrupted by server restart. Run the brief again."
                )
                save(db, run)
                db.execute("UPDATE jobs SET state='failed',error=?,updated=? WHERE campaign_id=? AND state='running'", (run["error"], now(), run["id"]))


def load(db, key):
    row = db.execute("SELECT data FROM campaigns WHERE id=?", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Campaign not found.")
    return json.loads(row[0])


def save(db, run):
    db.execute(
        "INSERT OR REPLACE INTO campaigns VALUES(?,?,?)",
        (run["id"], run["created"], json.dumps(run, ensure_ascii=False)),
    )


def create(brief: Brief, mode):
    run = dict(
        id=uuid4().hex,
        created=now(),
        mode=mode,
        brief=brief.model_dump(),
        status="running",
        step=1,
        error="",
        report=None,
        sources=[],
        reviews={},
        version=1,
        events=[],
        recipients=[],
    )
    with database() as db:
        save(db, run)
        if mode == "live":
            stamp = now()
            db.execute("INSERT INTO jobs(id,campaign_id,state,attempts,error,created,updated) VALUES(?,?,'pending',0,'',?,?)", (run["id"], run["id"], stamp, stamp))
    return run


@contextmanager
def change(key, version=None):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        run = load(db, key)
        if version is not None:
            if version != run["version"]:
                raise HTTPException(409, "This report changed. Reload before reviewing.")
            if run["status"] != "ready":
                raise HTTPException(409, "Wait for the run to finish.")
        yield db, run
        run["version"] += 1
        save(db, run)


def finish(key, brief, report, sources):
    report.check_channels(brief)
    report.quality_warnings = report.quality_report(sources, brief)
    with change(key) as (_, run):
        run.update(
            status="ready",
            step=5,
            report=report.model_dump(),
            sources=[s.model_dump() for s in sources],
            reviews={
                name: {"decision": "pending"}
                for name in ["plan", *[draft.channel for draft in report.drafts]]
            },
        )
    return run


def sample():
    from .planner import SAMPLE, example

    return finish(create(SAMPLE, "sample")["id"], SAMPLE, example(), [])


def summaries():
    with database() as db:
        rows = db.execute("SELECT data FROM campaigns ORDER BY created DESC").fetchall()
    for (data,) in rows:
        run = json.loads(data)
        yield {k: run[k] for k in ("id", "created", "status", "mode", "brief", "reviews")}


def job_record(campaign_id):
    with database() as db:
        row = db.execute("SELECT id,campaign_id,state,attempts,error,created,updated FROM jobs WHERE campaign_id=?", (campaign_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Background job not found.")
    return dict(zip(("id", "campaign_id", "state", "attempts", "error", "created", "updated"), row))
