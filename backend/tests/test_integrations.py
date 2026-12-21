import json

from fastapi.testclient import TestClient
import httpx
import pytest

from app.main import app
from app.planner import SAMPLE
from app.store import database


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ADOPLE_DB", str(tmp_path / "integrations.sqlite3"))
    for name in ("HUBSPOT_CLIENT_ID", "HUBSPOT_CLIENT_SECRET", "HUBSPOT_REDIRECT_URI",
                 "BREVO_API_KEY", "BREVO_FROM_EMAIL", "BREVO_FROM_NAME"):
        monkeypatch.delenv(name, raising=False)
    with TestClient(app) as test:
        from conftest import register
        register(test)
        yield test


def _qualified_lead(client, email="ada@example.org", company="Verified Co"):
    response = client.post("/api/leads", json={
        "company": company, "full_name": "Ada Buyer", "designation": "Director",
        "email": email, "industry": "Tools", "verification": "Verified",
        "evidence": ["https://example.org/team"], "status": "Qualified",
    })
    assert response.status_code == 201, response.text
    return response.json()


def test_mock_hubspot_upsert_duplicate_handling_status_and_retry(client):
    lead = _qualified_lead(client)
    first = client.post(f"/api/integrations/crm/sync/{lead['id']}")
    assert first.status_code == 200, first.text
    assert first.json()["mode"] == "MOCK" and first.json()["action"] == "created"
    contact_id = first.json()["contact_id"]

    second = client.post(f"/api/integrations/crm/sync/{lead['id']}")
    assert second.status_code == 200, second.text
    assert second.json()["action"] == "updated" and second.json()["contact_id"] == contact_id
    contacts = client.get("/api/integrations/hubspot/contacts").json()
    assert contacts["mode"] == "MOCK" and contacts["total"] == len(contacts["results"]) == 1
    assert contacts["results"][0]["properties"]["lastname"] == "Buyer"
    assert client.get(f"/api/leads/{lead['id']}").json()["hubspot_sync"]["status"] == "success"

    invalid = _qualified_lead(client, email="", company="Another Verified Co")
    rejected = client.post(f"/api/integrations/crm/sync/{invalid['id']}")
    assert rejected.status_code == 409
    assert client.get(f"/api/leads/{invalid['id']}").json()["hubspot_sync"]["status"] == "failed"
    assert client.get("/api/analytics").json()["crm_metrics"]["sync_failed"] == 1

    state = client.get("/api/integrations").json()
    assert state["mode"] == "MOCK CRM / EMAIL NOT CONFIGURED"
    assert state["crm"]["connected"] and not state["email"]["send_enabled"]
    assert "configure brevo" in state["email"]["status"].lower()


def test_fictional_demo_data_seeds_local_mock_contacts_idempotently(client):
    first = client.post("/api/integrations/hubspot/demo-data", json={})
    assert first.status_code == 200, first.text
    assert first.json()["created_or_refreshed"] == 3
    assert first.json()["contacts_total"] == 3
    contacts = client.get("/api/integrations/hubspot/contacts").json()
    assert contacts["mode"] == "MOCK" and contacts["total"] == 3
    assert all(item["email"].endswith(".example.test") for item in contacts["results"])
    assert all(item["mode"] == "MOCK" for item in contacts["results"])
    leads = client.get("/api/leads?q=SYNTHETIC%20DEMO%20ONLY").json()["items"]
    assert len(leads) == 3
    assert all(not item["consent"] and "SYNTHETIC DEMO ONLY" in item["notes"] for item in leads)

    second = client.post("/api/integrations/hubspot/demo-data", json={})
    assert second.status_code == 200, second.text
    assert second.json()["contacts_total"] == 3
    assert client.get("/api/leads?q=SYNTHETIC%20DEMO%20ONLY").json()["total"] == 3


def _ready_campaign(client):
    brief = SAMPLE.model_dump() | {"channels": ["Email"]}
    created = client.post("/api/runs", json={"mode": "local", "brief": brief})
    assert created.status_code == 201, created.text
    run = created.json()
    for item in ("plan", "Email"):
        response = client.post(f"/api/runs/{run['id']}/reviews/{item}", json={
            "version": run["version"], "decision": "approved",
            "reviewer": "Human reviewer", "note": "Reviewed",
        })
        assert response.status_code == 200, response.text
        run = response.json()
    recipient = client.post(f"/api/runs/{run['id']}/recipients", json={
        "version": run["version"], "channel": "Email", "name": "Test Customer",
        "address": "test@example.org", "source": "https://example.org/team",
        "proof": "consent record", "consent_date": "2024-12-01",
        "verified": True, "consent": True,
    })
    assert recipient.status_code == 200, recipient.text
    run = recipient.json()
    params = {"campaign_id": run["id"], "recipient_id": run["recipients"][0]["id"],
              "sender": "Reviewer", "postal": "100 Example Street"}
    preview = client.post("/api/integrations/email/preview", params=params, json={})
    assert preview.status_code == 200, preview.text
    assert preview.json()["mode"] == "LIVE" and "Subject:" in preview.json()["body"]
    return run, params, preview.json()


def test_brevo_approved_send_duplicate_retry_history_and_optout(client, monkeypatch):
    monkeypatch.setenv("BREVO_API_KEY", "test-api-key")
    monkeypatch.setenv("BREVO_FROM_EMAIL", "campaigns@example.org")
    monkeypatch.setenv("BREVO_FROM_NAME", "Test Sender")
    run, fields, preview = _ready_campaign(client)
    payload = fields | {"version": run["version"], "digest": preview["digest"], "approved": False}
    assert client.post("/api/integrations/email/send", json=payload).status_code == 403
    payload["approved"] = True
    requests = []
    def brevo_post(url, **kwargs):
        requests.append((url, kwargs))
        return httpx.Response(201, json={"messageId": "<brevo-test-id>"})
    monkeypatch.setattr("httpx.post", brevo_post)
    sent = client.post("/api/integrations/email/send", json=payload)
    assert sent.status_code == 200, sent.text
    assert sent.json()["mode"] == "LIVE" and sent.json()["status"] == "accepted"
    assert sent.json()["delivery"] == "unknown"
    assert "does not confirm delivery" in sent.json()["notice"].lower()
    assert sent.json()["message_id"] == "<brevo-test-id>"
    assert len(requests) == 1
    assert requests[0][0] == "https://api.brevo.com/v3/smtp/email"
    assert requests[0][1]["headers"]["api-key"] == "test-api-key"
    assert requests[0][1]["json"]["to"] == [{"email": "test@example.org"}]

    assert client.post("/api/integrations/email/retry", json=payload).status_code == 409
    history = client.get("/api/integrations/email/history").json()
    assert history["mode"] == "LIVE"
    assert {item["event"] for item in history["items"]} >= {"email_approved", "email_attempted", "email_sent"}
    analytics = client.get("/api/analytics").json()
    assert analytics["email_metrics"]["sent"] == 1
    assert analytics["email_metrics"]["delivered"] == 0

    assert client.post("/api/optouts", json={"address": "TEST@example.org"}).status_code == 200
    assert client.post("/api/integrations/email/test", params={"recipient": "test@example.org"}, json={}).status_code == 409
    blocked_preview = client.post("/api/integrations/email/preview", params=fields, json={})
    assert blocked_preview.status_code == 409
    assert "opted out" in blocked_preview.json()["detail"].lower()


def test_mock_integrations_are_workspace_isolated_and_require_authentication(client, monkeypatch):
    lead = _qualified_lead(client)
    assert client.post(f"/api/integrations/crm/sync/{lead['id']}").status_code == 200
    assert client.post("/api/optouts", json={"address": "stop@example.org"}).status_code == 200
    client.post("/api/auth/members", json={"email": "member@example.org", "role": "member"})
    with TestClient(app) as member:
        from conftest import register
        register(member, "member@example.org")
        assert member.get("/api/integrations").json()["crm"]["contacts"] == 0
        assert member.get("/api/integrations/hubspot/contacts").json()["results"] == []
        assert member.get("/api/integrations/email/history").json()["items"] == []
        assert member.get("/api/optouts").json() == []
        assert member.post(f"/api/integrations/crm/sync/{lead['id']}").status_code == 404

    client.post("/api/auth/logout", json={})
    assert client.get("/api/integrations").status_code == 401


def test_mock_mode_makes_no_external_http_requests(client, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Mock integrations must not make network requests")
    monkeypatch.setattr("httpx.request", forbidden)
    monkeypatch.setattr("httpx.get", forbidden)
    monkeypatch.setattr("httpx.post", forbidden)
    assert client.get("/api/integrations").status_code == 200
    assert client.get("/api/integrations/email/status").status_code == 200
    assert client.post("/api/integrations/email/test", params={"recipient": "owner@example.org"}, json={}).status_code == 503