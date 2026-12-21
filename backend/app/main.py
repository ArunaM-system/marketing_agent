from contextlib import asynccontextmanager
import logging
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import claude, store
from . import auth
from .models import Brief, CHANNELS, Edit, RequestRun, Review
from .outreach import router
from .leads import router as leads_router
from .integrations import router as integrations_router
from .analytics import router as analytics_router
from .planner import local_plan

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
log = logging.getLogger("adople")


@asynccontextmanager
async def lifespan(app):
    store.init()
    yield


app = FastAPI(title="Adople Campaign Studio", version="1.0.0", lifespan=lifespan)
trusted_hosts = [
    host.strip()
    for host in os.getenv(
        "TRUSTED_HOSTS", "localhost,127.0.0.1,testserver"
    ).split(",")
    if host.strip()
]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=trusted_hosts)
app.include_router(router)
app.include_router(leads_router)
app.include_router(integrations_router)
app.include_router(analytics_router)
app.include_router(auth.router)


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        origin = request.headers.get("origin")
        if origin and origin not in {
            f"http://{request.headers.get('host')}",
            f"https://{request.headers.get('host')}",
        }:
            return JSONResponse({"detail": "Cross-origin request refused."}, 403)
        public_auth = {"/api/auth/register", "/api/auth/login"}
        if request.url.path not in {"/api/health", *public_auth}:
            user = auth.authenticate(request)
            if not user:
                return JSONResponse({"detail": "Authentication required."}, 401)
            request.state.user = user
            if request.method not in {"GET", "HEAD", "OPTIONS"} and not auth.csrf_valid(request, user):
                return JSONResponse({"detail": "CSRF validation failed."}, 403)
            token = store.set_workspace(user["workspace_id"])
            try:
                response = await call_next(request)
            finally:
                store.reset_workspace(token)
        else:
            response = await call_next(request)
    else:
        response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/workspace")
def workspace(request: Request):
    if not list(store.summaries()):
        store.sample()
    return {"runs": list(store.summaries()), "live": claude.configured(), "channels": CHANNELS}


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/runs/{key}")
def get_run(key: str):
    with store.database() as db:
        return store.load(db, key)


@app.post("/api/sample", status_code=201)
def new_sample():
    return store.sample()


def run_live(key: str, brief: Brief, tenant: str):
    token = store.set_workspace(tenant)
    try:
        _run_live(key, brief, tenant)
    finally:
        store.reset_workspace(token)


def _run_live(key: str, brief: Brief, tenant: str):
    with store.database() as db:
        claimed = db.execute("UPDATE jobs SET state='running',attempts=attempts+1,updated=? WHERE campaign_id=? AND workspace_id=? AND state IN ('pending','failed') AND attempts<2", (store.now(), key, tenant)).rowcount
        if not claimed:
            return
    def progress(step):
        with store.change(key) as (_, job):
            job["step"] = step

    try:
        with httpx.Client(timeout=httpx.Timeout(150, connect=12)) as client:
            report, sources = claude.research(brief, progress, client)
        store.finish(key, brief, report, sources)
    except Exception as exc:
        error = (
            str(exc)
            if isinstance(exc, claude.ResearchError)
            else "Research encountered an unexpected error. No report was saved. Retry; if it persists, contact support with the campaign ID."
        )
        log.error("Campaign %s failed (%s)", key, type(exc).__name__)
        with store.change(key) as (_, job):
            job.update(status="failed", error=error)
        with store.database() as db:
            db.execute("UPDATE jobs SET state='failed',error=?,updated=? WHERE campaign_id=? AND workspace_id=? AND state='running'", (error, store.now(), key, tenant))
    else:
        with store.database() as db:
            db.execute("UPDATE jobs SET state='completed',error='',updated=? WHERE campaign_id=? AND workspace_id=? AND state='running'", (store.now(), key, tenant))


@app.post("/api/runs", status_code=201)
def new_run(data: RequestRun, tasks: BackgroundTasks, request: Request):
    tenant = request.state.user["workspace_id"]
    brief = data.brief
    if data.mode == "live":
        if request.state.user["role"] != "owner":
            raise HTTPException(403, "Workspace owner role required for live research jobs.")
        if not claude.configured():
            raise HTTPException(503, "Configure ANTHROPIC_API_KEY and restart for live research.")
        if urlsplit(brief.website).hostname.endswith((".example", ".test", ".invalid")):
            raise HTTPException(422, "Live research requires a real domain.")
        job = store.create(brief, data.mode, tenant)
        tasks.add_task(run_live, job["id"], brief, tenant)
        return job
    report = local_plan(brief)
    return store.finish(store.create(brief, data.mode, tenant)["id"], brief, report, [], tenant)


@app.get("/api/jobs/{campaign_id}")
def get_job(campaign_id: str):
    return store.job_record(campaign_id)


@app.post("/api/jobs/{campaign_id}/retry")
def retry_job(campaign_id: str, tasks: BackgroundTasks, request: Request):
    tenant = request.state.user["workspace_id"]
    with store.database() as db:
        job = db.execute("SELECT state,attempts FROM jobs WHERE campaign_id=? AND workspace_id=?", (campaign_id, tenant)).fetchone()
        if not job:
            raise HTTPException(404, "Background job not found.")
        if job[0] != "failed" or job[1] >= 2:
            raise HTTPException(409, "Only a failed job with a remaining attempt can be retried.")
        campaign = store.load(db, campaign_id, tenant)
        from .models import Brief
        brief = Brief.model_validate(campaign["brief"])
        db.execute("UPDATE jobs SET state='pending',error='',updated=? WHERE campaign_id=? AND workspace_id=? AND state='failed'", (store.now(), campaign_id, tenant))
        db.execute("UPDATE campaigns SET data=? WHERE id=? AND workspace_id=?", (json.dumps({**campaign, "status":"running", "error":""}), campaign_id, tenant))
    tasks.add_task(run_live, campaign_id, brief, tenant)
    return store.job_record(campaign_id)


@app.patch("/api/runs/{key}/drafts/{channel}")
def edit_draft(key: str, channel: str, data: Edit):
    with store.change(key, data.version) as (_, run):
        draft = next((d for d in run["report"]["drafts"] if d["channel"] == channel), None)
        if draft is None:
            raise HTTPException(404, "Draft not found.")
        if data.body != draft["body"]:
            draft["body"] = data.body
            run["reviews"][channel] = {"decision": "pending"}
            run["events"].append(
                dict(time=store.now(), item=channel, action="Edited draft. Review reset.")
            )
    return run


@app.post("/api/runs/{key}/reviews/{item}")
def review(key: str, item: str, data: Review):
    with store.change(key, data.version) as (_, run):
        if item not in run["reviews"]:
            raise HTTPException(404, "No such review item.")
        record = dict(time=store.now(), **data.model_dump())
        run["reviews"][item] = record
        run["events"].append(dict(item=item, action=data.decision, **record))
    return run


if (ROOT / "static" / "index.html").exists():
    app.mount("/", StaticFiles(directory=ROOT / "static", html=True), name="web")
