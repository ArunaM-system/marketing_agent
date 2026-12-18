"""Explicit disconnected CRM/email provider boundary; never reports mock success."""
import json
import os
from typing import Protocol

from fastapi import APIRouter, HTTPException
from pydantic import Field

from .models import Model
from .store import database, now, workspace_id

router = APIRouter(prefix="/api/integrations", tags=["integrations"])


class CRMProvider(Protocol):
    name: str
    def configured(self) -> bool: ...
    def upsert_contact(self, lead: dict) -> dict: ...


class HubSpotAdapter:
    name = "HubSpot"

    def configured(self):
        return bool(os.getenv("HUBSPOT_ACCESS_TOKEN"))

    def upsert_contact(self, lead):
        if not self.configured():
            raise RuntimeError("HubSpot is not connected.")
        raise RuntimeError("HubSpot API adapter is unavailable; no synchronization was attempted.")


class IntegrationConfig(Model):
    field_mapping: dict[str, str] = Field(default_factory=lambda: {"full_name": "firstname", "email": "email", "company": "company", "designation": "jobtitle"}, max_length=30)


@router.get("")
def status():
    crm = HubSpotAdapter()
    return {"crm": {"provider": crm.name, "connected": False, "status": "Not Connected" if not crm.configured() else "Credentials configured; provider operations unavailable", "sync_enabled": False}, "email": {"provider": "SMTP", "connected": False, "status": "Not Connected", "send_enabled": False}, "activity": "Existing campaign approval and manual-handoff history only; no provider delivery is claimed."}


@router.get("/config")
def get_config():
    with database() as db:
        row = db.execute("SELECT data FROM integration_config WHERE provider='HubSpot' AND workspace_id=?", (workspace_id(),)).fetchone()
    default = {"full_name": "firstname", "email": "email", "company": "company", "designation": "jobtitle"}
    return {"provider": "HubSpot", "field_mapping": json.loads(row[0]) if row else default, "connected": False}


@router.put("/config")
def save_config(data: IntegrationConfig):
    allowed = {"full_name", "email", "company", "designation", "phone", "website", "industry", "location"}
    if not set(data.field_mapping) <= allowed or any(not target.strip() or len(target) > 80 for target in data.field_mapping.values()):
        raise HTTPException(422, "Map supported lead fields to non-empty provider field names.")
    payload = json.dumps(data.field_mapping)
    with database() as db:
        db.execute("INSERT INTO integration_config(provider,data,updated,workspace_id) VALUES('HubSpot',?,?,?) ON CONFLICT(workspace_id,provider) DO UPDATE SET data=excluded.data,updated=excluded.updated", (payload, now(), workspace_id()))
    return {"provider": "HubSpot", "field_mapping": data.field_mapping, "connected": False, "notice": "Mapping saved; provider is not connected and no records were synchronized."}


@router.post("/crm/sync/{lead_id}")
def sync_lead(lead_id: str):
    raise HTTPException(503, "CRM synchronization is unavailable: no supported provider is connected. No data was sent.")


@router.post("/email/send")
def send_email():
    raise HTTPException(503, "Email sending is disabled. Review and approved manual handoff are available; no email was sent.")