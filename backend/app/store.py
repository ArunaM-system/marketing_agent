import json
import os
import sqlite3
from contextvars import ContextVar
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

from .models import Brief
from .migrations import migrate

_workspace: ContextVar[str | None] = ContextVar("workspace_id", default=None)


def workspace_id() -> str:
    value = _workspace.get()
    if not value:
        raise RuntimeError("Authenticated workspace context is required.")
    return value


def set_workspace(value: str):
    return _workspace.set(value)


def reset_workspace(token):
    _workspace.reset(token)


def now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def database():
    path = Path(os.getenv("ADOPLE_DB", "data/adople.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init():
    with database() as db:
        migrate(db)
        # Give the migration-created workspace only to the explicitly configured legacy owner.
        legacy_email = os.getenv("LEGACY_WORKSPACE_OWNER_EMAIL", "").strip().casefold()
        if legacy_email:
            owner = db.execute("SELECT id FROM users WHERE email=?", (legacy_email,)).fetchone()
            if owner:
                db.execute("INSERT OR IGNORE INTO memberships(user_id,workspace_id,role,created) VALUES(?,?,?,?)", (owner[0], "__legacy_workspace__", "owner", now()))
                db.execute("UPDATE workspaces SET name='Legacy workspace' WHERE id='__legacy_workspace__'")
        for data, tenant in db.execute("SELECT data,workspace_id FROM campaigns").fetchall():
            run = json.loads(data)
            if run["status"] == "running":
                run.update(
                    status="failed", error="Run interrupted by server restart. Run the brief again."
                )
                run["workspace_id"] = tenant
                save(db, run)
                db.execute("UPDATE jobs SET state='failed',error=?,updated=? WHERE campaign_id=? AND workspace_id=? AND state='running'", (run["error"], now(), run["id"], tenant))


def load(db, key, tenant=None):
    tenant = tenant or workspace_id()
    row = db.execute("SELECT data FROM campaigns WHERE id=? AND workspace_id=?", (key, tenant)).fetchone()
    if not row:
        raise HTTPException(404, "Campaign not found.")
    return json.loads(row[0])


def save(db, run):
    db.execute(
        "INSERT INTO campaigns(id,created,data,workspace_id) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET created=excluded.created,data=excluded.data WHERE campaigns.workspace_id=excluded.workspace_id",
        (run["id"], run["created"], json.dumps(run, ensure_ascii=False), run.get("workspace_id") or workspace_id()),
    )


def create(brief: Brief, mode, tenant=None):
    tenant = tenant or workspace_id()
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
        workspace_id=tenant,
    )
    with database() as db:
        save(db, run)
        if mode == "live":
            stamp = now()
            db.execute("INSERT INTO jobs(id,campaign_id,state,attempts,error,created,updated,workspace_id) VALUES(?,?,'pending',0,'',?,?,?)", (run["id"], run["id"], stamp, stamp, tenant))
    return run


@contextmanager
def change(key, version=None, tenant=None):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        run = load(db, key, tenant)
        if version is not None:
            if version != run["version"]:
                raise HTTPException(409, "This report changed. Reload before reviewing.")
            if run["status"] != "ready":
                raise HTTPException(409, "Wait for the run to finish.")
        yield db, run
        run["version"] += 1
        save(db, run)


def finish(key, brief, report, sources, tenant=None):
    report.check_channels(brief)
    report.quality_warnings = report.quality_report(sources, brief)
    with change(key, tenant=tenant) as (_, run):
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


def sample(tenant=None):
    from .planner import SAMPLE, example

    return finish(create(SAMPLE, "sample", tenant)["id"], SAMPLE, example(), [], tenant)


def summaries(tenant=None):
    tenant = tenant or workspace_id()
    with database() as db:
        rows = db.execute("SELECT data FROM campaigns WHERE workspace_id=? ORDER BY created DESC", (tenant,)).fetchall()
    for (data,) in rows:
        run = json.loads(data)
        yield {k: run[k] for k in ("id", "created", "status", "mode", "brief", "reviews")}


def job_record(campaign_id, tenant=None):
    tenant = tenant or workspace_id()
    with database() as db:
        row = db.execute("SELECT id,campaign_id,state,attempts,error,created,updated FROM jobs WHERE campaign_id=? AND workspace_id=?", (campaign_id, tenant)).fetchone()
    if not row:
        raise HTTPException(404, "Background job not found.")
    return dict(zip(("id", "campaign_id", "state", "attempts", "error", "created", "updated"), row))


def remove(key, tenant=None):
    tenant = tenant or workspace_id()
    with database() as db:
        cur = db.execute("DELETE FROM campaigns WHERE id=? AND workspace_id=?", (key, tenant))
        if cur.rowcount == 0:
            raise HTTPException(404, "Campaign not found.")
