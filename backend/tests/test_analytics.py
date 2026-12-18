from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.planner import SAMPLE


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ADOPLE_DB", str(tmp_path / "analytics.sqlite3"))
    monkeypatch.delenv("STUDIO_TOKEN", raising=False)
    with TestClient(app) as test:
        from conftest import register
        register(test)
        yield test


def test_kpis_filters_events_imports_and_exports_are_data_backed(client):
    campaign = client.post("/api/runs", json={"mode":"local","brief":SAMPLE.model_dump()}).json()
    payload={"company":"Acme","industry":"Tools","source":"Trade show","campaign_id":campaign["id"],"status":"Qualified"}
    lead=client.post("/api/leads",json=payload).json()
    data=client.get("/api/analytics",params={"campaign_id":campaign["id"]}).json()
    assert data["kpis"]["total_leads"]==1 and data["kpis"]["qualified_leads"]==1
    assert data["kpis"]["qualification_rate_percent"]==100.0
    assert data["kpis"]["customer_conversion_rate_percent"]==0.0
    assert data["email_metrics"]["opens"]==0
    assert data["source_performance"][0]["source"]=="Trade show"
    assert any(x["event"]=="lead_created" for x in data["activity"])
    converted={**payload,"status":"Converted"}
    client.put("/api/leads/"+lead["id"],json=converted)
    data=client.get("/api/analytics",params={"campaign_id":campaign["id"]}).json()
    assert data["kpis"]["converted_leads"]==1 and data["kpis"]["customer_conversion_rate_percent"]==100.0
    assert client.get("/api/analytics",params={"start":"2999-01-01"}).json()["kpis"]["total_leads"]==0
    assert client.get("/api/analytics",params={"start":"bad"}).status_code==422
    assert client.get("/api/analytics/export/csv").text.startswith("metric,value")
    assert client.get("/api/analytics/export/json").json()["kpis"]["total_leads"]==1


def test_empty_states_email_data_and_import_provenance(client):
    empty=client.get("/api/analytics").json()
    assert empty["kpis"]["qualification_rate_percent"] is None
    assert empty["email_metrics"]["opens"]==0
    assert client.post("/api/analytics/events",json={"event":"email_open"}).status_code==422
    imported=client.post("/api/analytics/import",json={"csv":"event,occurred_at,source\nemail_open,2026-01-03T00:00:00Z,verified_provider\n"}).json()
    assert imported["imported"]==1 and imported["source"]=="imported" and imported["imported_at"]
    assert client.get("/api/analytics").json()["email_metrics"]["opens"]==1
