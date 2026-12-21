from fastapi.testclient import TestClient
import pytest

from app import claude
from app.main import app
from app.planner import SAMPLE, local_plan


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ADOPLE_DB", str(tmp_path / "jobs.sqlite3"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "mock-test-key")
    monkeypatch.delenv("STUDIO_TOKEN", raising=False)
    with TestClient(app) as test:
        from conftest import register
        register(test)
        yield test


def test_persistent_job_lifecycle_failure_retry_and_duplicate_prevention(client, monkeypatch):
    attempts = []
    brief = SAMPLE.model_copy(update={"website": "https://example.org"})
    def flaky(*args, **kwargs):
        attempts.append(1)
        if len(attempts) == 1:
            raise claude.ResearchError("Temporary provider outage; retry.")
        return local_plan(brief), []
    monkeypatch.setattr(claude, "research", flaky)
    response = client.post("/api/runs", json={"mode": "live", "brief": brief.model_dump()})
    assert response.status_code == 201
    campaign_id = response.json()["id"]
    failed = client.get(f"/api/jobs/{campaign_id}").json()
    assert failed["state"] == "failed" and failed["attempts"] == 1
    retried = client.post(f"/api/jobs/{campaign_id}/retry")
    assert retried.status_code == 200, retried.text
    completed = client.get(f"/api/jobs/{campaign_id}").json()
    assert completed["state"] == "completed" and completed["attempts"] == 2
    assert len(attempts) == 2
    assert client.post(f"/api/jobs/{campaign_id}/retry").status_code == 409


def test_retry_is_workspace_scoped_and_requires_eligible_failed_job(client, monkeypatch):
    from conftest import register
    from app.store import database

    brief = SAMPLE.model_copy(update={"website": "https://example.org"})
    monkeypatch.setattr(claude, "research", lambda *args, **kwargs: (_ for _ in ()).throw(claude.ResearchError("Temporary failure")))
    campaign = client.post("/api/runs", json={"mode": "live", "brief": brief.model_dump()}).json()
    campaign_id = campaign["id"]
    assert client.get(f"/api/jobs/{campaign_id}").json()["state"] == "failed"
    with database() as db:
        db.execute("UPDATE jobs SET attempts=2 WHERE campaign_id=?", (campaign_id,))
    assert client.post(f"/api/jobs/{campaign_id}/retry").status_code == 409
    other = TestClient(app)
    try:
        register(other, "other-owner@example.org")
        assert other.get(f"/api/jobs/{campaign_id}").status_code == 404
        assert other.post(f"/api/jobs/{campaign_id}/retry").status_code == 404
    finally:
        other.close()