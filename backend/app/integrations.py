"""Workspace-scoped MOCK HubSpot and Brevo transactional email operations."""
import hmac
import json
import os
import re
from uuid import uuid4

import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from .leads import score as score_lead
from .models import Model
from .outreach import Handoff, make_preview
from .store import database, load, now, workspace_id

router = APIRouter(prefix="/api/integrations", tags=["integrations"])
DEMO_LEADS = [
    {
        "full_name": "Avery Northwind", "company": "Northwind Demo Tools",
        "designation": "Operations Director", "email": "avery.northwind@campaign-studio.example.test",
        "industry": "Industrial tools", "location": "Demo City", "source": "Fictional demo data",
    },
    {
        "full_name": "Jordan Contoso", "company": "Contoso Pump Works",
        "designation": "Procurement Manager", "email": "jordan.contoso@campaign-studio.example.test",
        "industry": "Pump manufacturing", "location": "Demo City", "source": "Fictional demo data",
    },
    {
        "full_name": "Riley Fabrikam", "company": "Fabrikam Flow Systems",
        "designation": "Managing Director", "email": "riley.fabrikam@campaign-studio.example.test",
        "industry": "Water systems", "location": "Demo City", "source": "Fictional demo data",
    },
]
DEFAULT_MAPPING = {
    "full_name": "firstname", "email": "email", "company": "company",
    "designation": "jobtitle", "phone": "phone", "status": "lifecyclestage",
}


def _config(db):
    row = db.execute(
        "SELECT data FROM integration_config WHERE provider='HubSpot' AND workspace_id=?",
        (workspace_id(),),
    ).fetchone()
    return json.loads(row[0]) if row else {}


def _save_config(db, config):
    db.execute(
        "INSERT INTO integration_config(provider,data,updated,workspace_id) VALUES('HubSpot',?,?,?) "
        "ON CONFLICT(workspace_id,provider) DO UPDATE SET data=excluded.data,updated=excluded.updated",
        (json.dumps(config), now(), workspace_id()),
    )


def _record(db, event, *, lead_id="", campaign_id="", payload=None, mode="SIMULATED"):
    provider = "Brevo" if mode == "LIVE" else "simulated"
    db.execute(
        "INSERT INTO analytics_events(id,event,campaign_id,lead_id,source,occurred,data,workspace_id) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (uuid4().hex, event, campaign_id, lead_id, provider, now(),
         json.dumps({"mode": mode, **(payload or {})}), workspace_id()),
    )


def _brevo_config():
    return {
        "api_key": os.getenv("BREVO_API_KEY", "").strip(),
        "from_email": os.getenv("BREVO_FROM_EMAIL", "").strip(),
        "from_name": os.getenv("BREVO_FROM_NAME", "Adople Campaign Studio").strip(),
    }


def _brevo_ready(config=None):
    config = config or _brevo_config()
    return bool(config["api_key"] and re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", config["from_email"]))


def _brevo_send(recipient, subject, text):
    config = _brevo_config()
    if not _brevo_ready(config):
        raise HTTPException(503, "Configure BREVO_API_KEY and a valid BREVO_FROM_EMAIL on the backend.")
    try:
        response = httpx.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={"api-key": config["api_key"], "accept": "application/json"},
            json={
                "sender": {"name": config["from_name"], "email": config["from_email"]},
                "to": [{"email": recipient}],
                "subject": subject,
                "textContent": text,
            },
            timeout=15.0,
        )
    except httpx.TimeoutException as exc:
        raise HTTPException(502, "Brevo request timed out; its outcome is unknown, so do not retry this message yet.") from exc
    except httpx.RequestError as exc:
        raise HTTPException(502, "Could not confirm Brevo accepted the message; its outcome is unknown, so do not retry yet.") from exc

    if response.status_code != 201:
        if response.status_code >= 500:
            raise HTTPException(502, "Brevo returned a server error; message acceptance is unknown, so do not retry yet.")
        raise HTTPException(502, f"Brevo rejected the message (HTTP {response.status_code}). Check the sender and Brevo account configuration.")
    try:
        message_id = str(response.json().get("messageId", ""))[:240]
    except (ValueError, AttributeError):
        message_id = ""
    return message_id


def _lead(db, lead_id):
    row = db.execute(
        "SELECT data FROM leads WHERE id=? AND workspace_id=?", (lead_id, workspace_id())
    ).fetchone()
    if not row:
        raise HTTPException(404, "Lead not found.")
    return json.loads(row[0])


class IntegrationConfig(Model):
    field_mapping: dict[str, str] = Field(default_factory=lambda: dict(DEFAULT_MAPPING), max_length=30)


class ApprovedSend(BaseModel):
    campaign_id: str = Field(min_length=1, max_length=64)
    recipient_id: str = Field(min_length=1, max_length=64)
    sender: str = Field(min_length=1, max_length=240)
    postal: str = Field(min_length=1, max_length=240)
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    version: int = Field(ge=1)
    approved: bool


@router.get("")
def status():
    with database() as db:
        config = _config(db)
        contacts = config.get("mock_contacts", [])
    email_config = _brevo_config()
    email_ready = _brevo_ready(email_config)
    return {
        "mode": "MOCK CRM / BREVO EMAIL" if email_ready else "MOCK CRM / EMAIL NOT CONFIGURED",
        "crm": {
            "provider": "Mock HubSpot", "connected": True, "status": "MOCK mode ready",
            "sync_enabled": True, "contacts": len(contacts),
        },
        "email": {
            "provider": "Brevo", "connected": email_ready,
            "status": "Brevo transactional email ready" if email_ready else "Configure Brevo API key and verified sender on the backend",
            "send_enabled": email_ready, "webhook_verified": False,
        },
        "activity": "HubSpot remains MOCK. Email is sent through Brevo only after exact-preview approval; accepted messages are not proof of delivery.",
    }


@router.get("/config")
def get_config():
    with database() as db:
        config = _config(db)
    return {
        "provider": "Mock HubSpot", "mode": "MOCK",
        "field_mapping": config.get("field_mapping", DEFAULT_MAPPING), "connected": True,
    }


@router.put("/config")
def save_config(data: IntegrationConfig):
    allowed = set(DEFAULT_MAPPING)
    if not set(data.field_mapping) <= allowed or any(
        not value.strip() or len(value) > 80 for value in data.field_mapping.values()
    ):
        raise HTTPException(422, "Map supported lead fields to non-empty mock contact fields.")
    with database() as db:
        config = _config(db)
        config["field_mapping"] = data.field_mapping
        _save_config(db, config)
    return {
        "provider": "Mock HubSpot", "mode": "MOCK", "field_mapping": data.field_mapping,
        "connected": True, "notice": "MOCK field mapping saved locally; no provider contacted.",
    }


@router.get("/hubspot/authorize")
def mock_hubspot_authorize():
    return {"mode": "MOCK", "connected": True,
            "notice": "MOCK HubSpot is ready. No OAuth or external connection was performed."}


@router.get("/hubspot/callback", include_in_schema=False)
def disabled_hubspot_callback():
    raise HTTPException(404, "HubSpot OAuth is disabled; this application uses MOCK HubSpot only.")


@router.post("/hubspot/disconnect")
def mock_hubspot_disconnect():
    return {"mode": "MOCK", "connected": True,
            "notice": "MOCK HubSpot remains available; no external connection exists to disconnect."}


@router.get("/hubspot/contacts")
def mock_hubspot_contacts(limit: int = Query(default=100, ge=1, le=100)):
    with database() as db:
        contacts = _config(db).get("mock_contacts", [])
    return {"mode": "MOCK", "results": contacts[:limit], "total": len(contacts)}


@router.post("/hubspot/demo-data")
def create_mock_demo_data(request: Request):
    """Create idempotent synthetic-only leads and local MOCK contacts for a client walkthrough."""
    if request.state.user["role"] != "owner":
        raise HTTPException(403, "Workspace owner role required to create demo records.")

    lead_ids = []
    with database() as db:
        for demo in DEMO_LEADS:
            row = db.execute(
                "SELECT id,data FROM leads WHERE workspace_id=? AND lower(json_extract(data,'$.email'))=?",
                (workspace_id(), demo["email"].casefold()),
            ).fetchone()
            if row:
                saved = json.loads(row[1])
                if saved.get("source") != "Fictional demo data" or "SYNTHETIC DEMO ONLY" not in saved.get("notes", ""):
                    raise HTTPException(409, "A non-demo lead already uses a reserved demo address; no demo data was changed.")
                lead_ids.append(row[0])
                continue

            item = {
                **demo,
                "id": uuid4().hex,
                "website": "https://example.test",
                "phone": "",
                "campaign_id": "",
                "status": "Qualified",
                "priority": "Medium",
                "notes": "SYNTHETIC DEMO ONLY. Fictional company and person; not a real prospect. Do not contact.",
                "evidence": ["https://example.org/fictional-demo-reference"],
                "verification": "Partially verified",
                "consent": False,
            }
            stamp = now()
            db.execute(
                "INSERT INTO leads(id,created,updated,data,workspace_id) VALUES(?,?,?,?,?)",
                (item["id"], stamp, stamp, json.dumps(item), workspace_id()),
            )
            db.execute(
                "INSERT INTO analytics_events(id,event,campaign_id,lead_id,source,occurred,data,workspace_id) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (uuid4().hex, "lead_created", "", item["id"], "demo", stamp,
                 json.dumps({"lead_source": item["source"], "synthetic": True}), workspace_id()),
            )
            lead_ids.append(item["id"])

    contacts = [sync_lead(lead_id) for lead_id in lead_ids]
    with database() as db:
        total = len(_config(db).get("mock_contacts", []))
    return {
        "mode": "MOCK", "created_or_refreshed": len(contacts), "contacts_total": total,
        "notice": "Fictional .test demo leads were added and synced only to this workspace's local MOCK contact list. No external provider was contacted; demo records have no consent and must not be emailed.",
    }


@router.post("/crm/sync/{lead_id}")
def sync_lead(lead_id: str):
    """Upsert a qualified lead into this workspace's local MOCK HubSpot contact list."""
    failure = ""
    with database() as db:
        lead = _lead(db, lead_id)
        if lead.get("status") != "Qualified" or score_lead(lead)["score"] < 65:
            failure = "Only leads marked Qualified with a score of at least 65 can sync."
        email = (lead.get("email") or "").strip().casefold()
        if not failure and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            failure = "A valid email address is required for MOCK contact upsert."
        if failure:
            stamp = now()
            lead["hubspot_sync"] = {"status": "failed", "mode": "MOCK", "provider": "Mock HubSpot",
                                    "error": failure, "failed_at": stamp}
            db.execute("UPDATE leads SET data=?,updated=? WHERE id=? AND workspace_id=?",
                       (json.dumps(lead), stamp, lead_id, workspace_id()))
            _record(db, "crm_sync", lead_id=lead_id, campaign_id=lead.get("campaign_id", ""),
                    payload={"status": "failed", "provider": "Mock HubSpot", "error": failure})
        else:
            db.execute("BEGIN IMMEDIATE")
            config = _config(db)
            contacts = config.setdefault("mock_contacts", [])
            mapping = config.get("field_mapping", DEFAULT_MAPPING)
            parts = lead.get("full_name", "").strip().split(maxsplit=1)
            values = {
                "full_name": parts[0] if parts else "", "email": email,
                "company": lead.get("company"), "designation": lead.get("designation"),
                "phone": lead.get("phone"), "status": "lead",
            }
            properties = {mapping[key]: value for key, value in values.items()
                          if value and mapping.get(key)}
            if len(parts) > 1:
                properties["lastname"] = parts[1]
            existing = next((item for item in contacts if item.get("email", "").casefold() == email), None)
            stamp = now()
            action = "updated" if existing else "created"
            if existing:
                existing["properties"].update(properties)
                existing.update(updated_at=stamp, mode="MOCK")
                contact_id = existing["id"]
            else:
                contact_id = uuid4().hex
                contacts.append({"id": contact_id, "email": email, "properties": properties,
                                 "created_at": stamp, "updated_at": stamp, "mode": "MOCK"})
            sync = {"status": "success", "mode": "MOCK", "provider": "Mock HubSpot",
                    "contact_id": contact_id, "action": action, "synced_at": stamp, "error": ""}
            lead["hubspot_sync"] = sync
            db.execute("UPDATE leads SET data=?,updated=? WHERE id=? AND workspace_id=?",
                       (json.dumps(lead), stamp, lead_id, workspace_id()))
            _save_config(db, config)
            _record(db, "crm_sync", lead_id=lead_id, campaign_id=lead.get("campaign_id", ""),
                    payload={"status": "success", "action": action, "provider": "Mock HubSpot",
                             "contact_id": contact_id})
    if failure:
        raise HTTPException(409, failure)
    return sync


def _recipient_address(db, run, recipient_id):
    recipient = next((r for r in run.get("recipients", [])
                      if r.get("id") == recipient_id and r.get("channel") == "Email"), None)
    if not recipient or not recipient.get("consent") or not recipient.get("verified"):
        raise HTTPException(409, "Verified email recipient and recorded consent are required.")
    if db.execute("SELECT 1 FROM optouts WHERE workspace_id=? AND address=?",
                  (workspace_id(), recipient["address"].lower())).fetchone():
        raise HTTPException(409, "This recipient has opted out. Email send blocked.")
    return recipient


@router.post("/email/test")
def send_test_email(recipient: str, request: Request):
    if request.state.user["role"] != "owner":
        raise HTTPException(403, "Workspace owner role required to send test email.")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", recipient):
        raise HTTPException(422, "Enter a valid test recipient email.")
    with database() as db:
        if db.execute("SELECT 1 FROM optouts WHERE workspace_id=? AND address=?",
                      (workspace_id(), recipient.casefold())).fetchone():
            raise HTTPException(409, "This recipient has opted out. Test email blocked.")
    message_id = _brevo_send(recipient.casefold(), "Adople Campaign Studio test email", "Brevo email integration test.")
    with database() as db:
        _record(db, "email_test_sent", payload={"status": "accepted", "provider": "Brevo",
                "recipient": recipient.casefold(), "message_id": message_id}, mode="LIVE")
    return {"mode": "LIVE", "recipient": recipient.casefold(), "status": "accepted",
            "notice": f"Brevo accepted the test email for {recipient.casefold()}; acceptance does not confirm delivery."}


@router.get("/email/status")
def email_status():
    ready = _brevo_ready()
    return {"mode": "LIVE" if ready else "NOT_CONFIGURED", "provider": "Brevo",
            "configured": ready, "verified": False,
            "status": "Brevo transactional email configured; delivery tracking requires webhooks." if ready else "Configure BREVO_API_KEY and BREVO_FROM_EMAIL.",
            "send_enabled": ready, "delivery_enabled": False}


@router.post("/email/preview")
def email_preview(campaign_id: str, recipient_id: str, sender: str, postal: str):
    with database() as db:
        run = load(db, campaign_id)
        recipient = _recipient_address(db, run, recipient_id)
        message = make_preview(
            db, run, Handoff(version=run["version"], recipient=recipient_id, sender=sender, postal=postal)
        )
        match = re.match(r"(?is)^Subject:\s*([^\r\n]+)\r?\n\r?\n", message["body"])
        if not match:
            raise HTTPException(422, "Email draft must contain a Subject line and message body.")
        return {**message, "subject": match.group(1).strip(), "campaign_id": campaign_id,
                "recipient_id": recipient_id, "mode": "LIVE" if _brevo_ready() else "NOT_CONFIGURED"}


def _send_approved_email(data: ApprovedSend):
    if not data.approved:
        raise HTTPException(403, "Explicit approval of this exact email is required.")
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT data FROM campaigns WHERE id=? AND workspace_id=?",
                         (data.campaign_id, workspace_id())).fetchone()
        if not row:
            raise HTTPException(404, "Campaign not found.")
        run = json.loads(row[0])
        recipient = _recipient_address(db, run, data.recipient_id)
        if run.get("mode") == "sample" or run.get("status") != "ready":
            raise HTTPException(409, "Only a ready, non-sample campaign can send email.")
        message = make_preview(
            db, run, Handoff(version=data.version, recipient=data.recipient_id,
                             sender=data.sender, postal=data.postal)
        )
        match = re.match(r"(?is)^Subject:\s*([^\r\n]+)\r?\n\r?\n(.+)$", message["body"])
        if not match:
            raise HTTPException(422, "Email draft must contain a Subject line and message body.")
        if not hmac.compare_digest(data.digest, message["digest"]):
            raise HTTPException(409, "Draft or recipient changed since review. Generate and approve a fresh preview.")
        duplicate = db.execute(
            "SELECT 1 FROM analytics_events WHERE workspace_id=? AND event IN ('email_attempted','email_sent') "
            "AND json_extract(data,'$.digest')=?",
            (workspace_id(), data.digest),
        ).fetchone()
        if duplicate:
            raise HTTPException(409, "This exact email already has a provider attempt; duplicate send blocked.")
        if not _brevo_ready():
            raise HTTPException(503, "Configure BREVO_API_KEY and BREVO_FROM_EMAIL before sending.")
        # Persist the attempt before network I/O: if the request times out after provider acceptance,
        # a later click cannot accidentally send the same message twice.
        stamp = now()
        _record(db, "email_approved", campaign_id=data.campaign_id,
                payload={"status": "approved", "digest": data.digest,
                         "recipient": recipient["address"]}, mode="LIVE")
        _record(db, "email_attempted", campaign_id=data.campaign_id,
                payload={"status": "attempting", "digest": data.digest,
                         "recipient": recipient["address"], "subject": match.group(1).strip(),
                         "attempted_at": stamp}, mode="LIVE")
        # Keep current validated content available after transaction commits.
        body = match.group(2)

    try:
        message_id = _brevo_send(recipient["address"], match.group(1).strip(), body)
    except HTTPException as exc:
        with database() as db:
            _record(db, "email_failed", campaign_id=data.campaign_id,
                    payload={"status": "failed", "digest": data.digest,
                             "recipient": recipient["address"], "error": exc.detail}, mode="LIVE")
        raise

    stamp = now()
    result = {"mode": "LIVE", "status": "accepted", "provider": "Brevo",
              "recipient": recipient["address"], "campaign_id": data.campaign_id,
              "subject": match.group(1).strip(), "digest": data.digest, "accepted_at": stamp,
              "message_id": message_id, "delivery": "unknown",
              "notice": "Brevo accepted the email; this does not confirm delivery."}
    with database() as db:
        _record(db, "email_sent", campaign_id=data.campaign_id, payload=result, mode="LIVE")
    return result


@router.post("/email/send")
def send_approved_email(data: ApprovedSend, request: Request):
    if request.state.user["role"] != "owner":
        raise HTTPException(403, "Workspace owner role required to send live email.")
    return _send_approved_email(data)


@router.post("/email/retry")
def retry_email(data: ApprovedSend, request: Request):
    """Retries are intentionally not automatic because a timed-out provider call may have succeeded."""
    if request.state.user["role"] != "owner":
        raise HTTPException(403, "Workspace owner role required to retry live email.")
    with database() as db:
        attempted = db.execute(
            "SELECT 1 FROM analytics_events WHERE workspace_id=? AND event IN ('email_attempted','email_sent') "
            "AND json_extract(data,'$.digest')=?", (workspace_id(), data.digest),
        ).fetchone()
    if attempted:
        raise HTTPException(409, "A Brevo attempt already exists. Check Brevo activity before manually sending again.")
    return _send_approved_email(data)


@router.get("/email/history")
def email_history(limit: int = Query(default=100, ge=1, le=500)):
    with database() as db:
        rows = db.execute(
            "SELECT id,event,campaign_id,occurred,data FROM analytics_events "
            "WHERE workspace_id=? AND event LIKE 'email_%' ORDER BY occurred DESC LIMIT ?",
            (workspace_id(), limit),
        ).fetchall()
    return {"mode": "LIVE", "items": [
        {"id": row[0], "event": row[1], "campaign_id": row[2], "occurred_at": row[3], **json.loads(row[4])}
        for row in rows
    ]}