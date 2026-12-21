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


def test_csv_and_json_exports_match_selected_dashboard_filters(client):
    first = client.post("/api/runs", json={"mode": "local", "brief": SAMPLE.model_dump()}).json()
    second_brief = SAMPLE.model_copy(update={"company": "Other Demo Company"})
    second = client.post("/api/runs", json={"mode": "local", "brief": second_brief.model_dump()}).json()
    for campaign, company, status in ((first, "First", "Qualified"), (first, "Second", "Converted"), (second, "Other", "New")):
        client.post("/api/leads", json={"company": company, "industry": "Tools", "source": "Demo", "campaign_id": campaign["id"], "status": status})
    with client as test:
        from app.store import database
        with database() as db:
            db.execute("UPDATE leads SET created='2026-04-10T12:00:00+00:00' WHERE json_extract(data,'$.company')='First'")
            db.execute("UPDATE leads SET created='2026-04-12T12:00:00+00:00' WHERE json_extract(data,'$.company')='Second'")
            db.execute("UPDATE leads SET created='2026-04-11T12:00:00+00:00' WHERE json_extract(data,'$.company')='Other'")
        params = {"campaign_id": first["id"], "start": "2026-04-10", "end": "2026-04-11"}
        dashboard = test.get("/api/analytics", params=params)
        json_export = test.get("/api/analytics/export/json", params=params)
        csv_export = test.get("/api/analytics/export/csv", params=params)
        assert dashboard.status_code == json_export.status_code == csv_export.status_code == 200
        assert json_export.json() == dashboard.json()
        assert dashboard.json()["kpis"]["total_leads"] == 1
        rows = {row["metric"]: row for row in __import__("csv").DictReader(csv_export.text.splitlines())}
        assert rows["total_leads"]["value"] == str(dashboard.json()["kpis"]["total_leads"])
        assert rows["qualified_leads"]["value"] == str(dashboard.json()["kpis"]["qualified_leads"])
        assert rows["total_leads"]["period_start"] == params["start"]
        assert rows["total_leads"]["period_end"] == params["end"]
        assert rows["total_leads"]["campaign_filter"] == first["id"]
        for path in ("/api/analytics", "/api/analytics/export/json", "/api/analytics/export/csv"):
            assert test.get(path, params={"start": "not-a-date"}).status_code == 422
            assert test.get(path, params={"start": "2026-04-12", "end": "2026-04-10"}).status_code == 422
