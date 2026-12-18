from fastapi.testclient import TestClient
import pytest

from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ADOPLE_DB", str(tmp_path / "integrations.sqlite3"))
    monkeypatch.delenv("STUDIO_TOKEN", raising=False)
    monkeypatch.delenv("HUBSPOT_ACCESS_TOKEN", raising=False)
    with TestClient(app) as test:
        from conftest import register
        register(test)
        yield test


def test_provider_status_mapping_and_safe_disconnected_operations(client):
    state = client.get("/api/integrations").json()
    assert state["crm"]["connected"] is False and state["email"]["connected"] is False
    saved = client.put("/api/integrations/config", json={"field_mapping": {"email": "emailAddress", "company": "companyName"}})
    assert saved.status_code == 200 and saved.json()["connected"] is False
    assert client.get("/api/integrations/config").json()["field_mapping"]["email"] == "emailAddress"
    assert client.put("/api/integrations/config", json={"field_mapping": {"email": ""}}).status_code == 422
    sync = client.post("/api/integrations/crm/sync/missing")
    assert sync.status_code == 503 and "No data was sent" in sync.json()["detail"]
    send = client.post("/api/integrations/email/send")
    assert send.status_code == 503 and "no email was sent" in send.json()["detail"]