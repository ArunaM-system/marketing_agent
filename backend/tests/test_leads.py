import csv
import io

from fastapi.testclient import TestClient
import pytest

from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ADOPLE_DB", str(tmp_path / "leads.sqlite3"))
    monkeypatch.delenv("STUDIO_TOKEN", raising=False)
    with TestClient(app) as test:
        from conftest import register
        register(test)
        yield test


def test_lead_lifecycle_scoring_search_dedupe_and_exports(client):
    payload = {"company": "Acme Tools", "full_name": "Alex Buyer", "industry": "Manufacturing",
               "designation": "Procurement Manager", "email": "Alex@example.org", "website": "https://acme.org",
               "verification": "Verified", "evidence": ["https://acme.org/team"], "priority": "High"}
    response = client.post("/api/leads", json=payload)
    assert response.status_code == 201, response.text
    lead = response.json()
    assert lead["score"] == 100 and lead["classification"] == "Qualified"
    assert "not a validated prediction" in lead["disclaimer"]
    assert client.post("/api/leads", json=payload).status_code == 409
    assert client.get("/api/leads", params={"q": "alex", "priority": "High", "classification": "Qualified"}).json()["total"] == 1
    changed = {**payload, "status": "Converted", "notes": "Sale confirmed", "email": "alex@example.org"}
    assert client.put("/api/leads/" + lead["id"], json=changed).json()["status"] == "Converted"
    assert client.get("/api/leads/export/json").json()["items"][0]["status"] == "Converted"
    exported = client.get("/api/leads/export/csv")
    assert exported.status_code == 200 and "Alex Buyer" in exported.text
    assert client.delete("/api/leads/" + lead["id"]).status_code == 204
    assert client.get("/api/leads/" + lead["id"]).status_code == 404


def test_csv_validation_duplicate_and_partial_error_reporting(client):
    result = client.post("/api/leads/import", json={"csv": "company,email,industry\nAcme,good@example.org,Tools\nAcme,broken,Tools\n"}).json()
    assert result["created"] == 1 and len(result["errors"]) == 1
    duplicate = client.post("/api/leads/import", json={"csv": "company,email\nOther,GOOD@example.org\n"}).json()
    assert duplicate["created"] == 0 and len(duplicate["duplicates"]) == 1
    assert client.post("/api/leads/import", json={"csv": "email\na@b.org\n"}).status_code == 422
    assert client.post("/api/leads", json={"company": "Bad", "email": "not-an-email"}).status_code == 422


def test_discovery_returns_explicitly_unverified_prompts_not_invented_contacts(client):
    response = client.post("/api/leads/discover", json={"company": "Acme", "industry": "Manufacturing"})
    assert response.status_code == 200
    body = response.json()
    assert body["verified"] is False and len(body["candidates"]) == 3
    assert all(not row["full_name"] and not row["email"] and row["verification"] == "Unverified" for row in body["candidates"])
