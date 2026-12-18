import sqlite3
import os
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.migrations import migrate
from app.planner import SAMPLE


@pytest.fixture
def users(tmp_path, monkeypatch):
    monkeypatch.setenv("ADOPLE_DB", str(tmp_path / "security.sqlite3"))
    with TestClient(app) as owner, TestClient(app) as member:
        owner_result = owner.post("/api/auth/register", json={"email": "owner@example.org", "password": "OwnerPassword123"})
        member_result = member.post("/api/auth/register", json={"email": "member@example.org", "password": "MemberPassword123"})
        assert owner_result.status_code == member_result.status_code == 201
        assert "httponly" in owner_result.headers["set-cookie"].lower()
        assert "argon2id" in _password_hash(tmp_path / "security.sqlite3", "owner@example.org")
        yield owner, member, owner_result.json(), member_result.json()


def _password_hash(path, email):
    with sqlite3.connect(path) as db:
        return db.execute("SELECT password_hash FROM users WHERE email=?", (email,)).fetchone()[0]


def _campaign(client, name):
    brief = SAMPLE.model_dump() | {"company": name}
    response = client.post("/api/runs", json={"mode": "local", "brief": brief})
    assert response.status_code == 201, response.text
    return response.json()


def test_workspace_records_exports_imports_jobs_and_direct_ids_are_isolated(users):
    owner, member, owner_account, member_account = users
    campaign = _campaign(owner, "Owner Secret")
    assert _campaign(member, "Member Private")["brief"]["company"] == "Member Private"
    owner_lead = owner.post("/api/leads", json={"company": "Owner Lead", "email": "lead@owner.test", "campaign_id": campaign["id"]}).json()
    assert owner_lead["id"]
    owner.put("/api/integrations/config", json={"field_mapping": {"email": "private_owner_email"}})
    owner.post("/api/optouts", json={"address": "blocked@owner.test"})
    owner.post("/api/analytics/events", json={"event": "lead_qualified", "campaign_id": campaign["id"], "lead_id": owner_lead["id"]})
    owner.post("/api/analytics/import", json={"csv": "event,occurred_at,campaign_id\nlead_qualified,2026-01-01T00:00:00Z," + campaign["id"] + "\n"})

    assert member.get("/api/runs/" + campaign["id"]).status_code == 404
    assert member.get("/api/jobs/" + campaign["id"]).status_code == 404
    assert member.get("/api/leads/" + owner_lead["id"]).status_code == 404
    assert member.get("/api/workspace").json()["runs"]
    assert all(x["brief"]["company"] != "Owner Secret" for x in member.get("/api/workspace").json()["runs"])
    assert member.get("/api/leads").json()["total"] == 0
    assert "Owner Lead" not in member.get("/api/leads/export/csv").text
    assert member.get("/api/leads/export/json").json()["items"] == []
    assert member.get("/api/analytics").json()["kpis"]["total_leads"] == 0
    assert member.get("/api/analytics/export/json").json()["activity"] == []
    assert "Owner Secret" not in member.get("/api/analytics/export/csv").text
    assert member.get("/api/integrations/config").json()["field_mapping"]["email"] != "private_owner_email"
    assert member.get("/api/optouts").json() == []
    assert member.post("/api/analytics/events", json={"event": "lead_qualified", "campaign_id": campaign["id"], "lead_id": owner_lead["id"]}).status_code == 404
    imported = member.post("/api/leads/import", json={"csv": "company,campaign_id\nInjected," + campaign["id"] + "\n"}).json()
    assert imported["created"] == 0 and imported["errors"]
    assert member.post("/api/jobs/" + campaign["id"] + "/retry").status_code == 404

    owner.post("/api/auth/logout", json={})
    assert owner.get("/api/workspace").status_code == 401


def test_member_roles_workspace_switching_and_csrf(users):
    owner, member, owner_account, member_account = users
    csrf = owner.cookies.get("adople_csrf")
    assert owner.post("/api/sample", json={}, headers={"X-CSRF-Token": "wrong"}).status_code == 403
    owner.post("/api/auth/members", json={"email": "member@example.org", "role": "member"})
    member.get("/api/auth/session")
    assert member.post("/api/auth/switch-workspace", json={"workspace_id": owner_account["active_workspace_id"]}).status_code == 200
    assert member.post("/api/auth/workspaces", json={"name": "forbidden"}).status_code == 201
    # A member may create a workspace of their own, but cannot add members to the owner's workspace.
    member.post("/api/auth/switch-workspace", json={"workspace_id": owner_account["active_workspace_id"]})
    assert member.post("/api/auth/members", json={"email": "owner@example.org", "role": "owner"}).status_code == 403
    assert owner.cookies.get("adople_csrf") == csrf


def test_registration_validation_login_idle_absolute_expiration_and_membership_revocation(users):
    owner, member, owner_account, member_account = users
    assert owner.post("/api/auth/register", json={"email": "bad", "password": "StrongPass12345"}).status_code == 422
    assert owner.post("/api/auth/register", json={"email": "third@example.org", "password": "short"}).status_code == 422
    assert owner.post("/api/auth/register", json={"email": "third@example.org", "password": "lettersletters"}).status_code == 422
    assert owner.post("/api/auth/register", json={"email": "OWNER@example.org", "password": "StrongPass12345"}).status_code == 409
    logout = owner.post("/api/auth/logout", json={})
    assert logout.status_code == 204
    assert owner.get("/api/auth/session").status_code == 401
    bad_login = owner.post("/api/auth/login", json={"email": "owner@example.org", "password": "WrongPassword123"})
    assert bad_login.status_code == 401
    assert owner.post("/api/auth/login", json={"email": "OWNER@example.org", "password": "OwnerPassword123"}).status_code == 200

    session_token = owner.cookies.get("adople_session")
    from app.auth import digest
    with sqlite3.connect(os.environ["ADOPLE_DB"]) as db:
        db.execute("UPDATE sessions SET last_seen=? WHERE token_hash=?", ((datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat(), digest(session_token)))
    assert owner.get("/api/auth/session").status_code == 401

    assert owner.post("/api/auth/login", json={"email": "owner@example.org", "password": "OwnerPassword123"}).status_code == 200
    session_token = owner.cookies.get("adople_session")
    with sqlite3.connect(os.environ["ADOPLE_DB"]) as db:
        db.execute("UPDATE sessions SET expires_at=? WHERE token_hash=?", ((datetime.now(timezone.utc) - timedelta(microseconds=1)).isoformat(), digest(session_token)))
    assert owner.get("/api/auth/session").status_code == 401

    assert owner.post("/api/auth/login", json={"email": "owner@example.org", "password": "OwnerPassword123"}).status_code == 200
    session_token = owner.cookies.get("adople_session")
    with sqlite3.connect(os.environ["ADOPLE_DB"]) as db:
        db.execute("DELETE FROM memberships WHERE user_id=(SELECT user_id FROM sessions WHERE token_hash=?) AND workspace_id=(SELECT workspace_id FROM sessions WHERE token_hash=?)", (digest(session_token), digest(session_token)))
    assert owner.get("/api/auth/session").status_code == 401


def test_migration_from_empty_database_is_idempotent(tmp_path):
    connection = sqlite3.connect(tmp_path / "empty.sqlite3")
    migrate(connection)
    migrate(connection)
    assert connection.execute("SELECT count(*) FROM schema_migrations").fetchone() == (2,)
    assert connection.execute("SELECT id FROM workspaces WHERE id='__legacy_workspace__'").fetchone()
    connection.close()


def test_legacy_migration_assigns_existing_rows_without_changing_payloads(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    connection = sqlite3.connect(path)
    connection.executescript("""
      CREATE TABLE campaigns(id TEXT PRIMARY KEY,created TEXT NOT NULL,data TEXT NOT NULL);
      CREATE TABLE leads(id TEXT PRIMARY KEY,created TEXT NOT NULL,updated TEXT NOT NULL,data TEXT NOT NULL);
      CREATE TABLE jobs(id TEXT PRIMARY KEY,campaign_id TEXT NOT NULL,state TEXT NOT NULL,attempts INTEGER NOT NULL DEFAULT 0,error TEXT NOT NULL DEFAULT '',created TEXT NOT NULL,updated TEXT NOT NULL);
      CREATE TABLE analytics_events(id TEXT PRIMARY KEY,event TEXT NOT NULL,campaign_id TEXT NOT NULL DEFAULT '',lead_id TEXT NOT NULL DEFAULT '',source TEXT NOT NULL,occurred TEXT NOT NULL,data TEXT NOT NULL);
      CREATE TABLE integration_config(provider TEXT PRIMARY KEY,data TEXT NOT NULL,updated TEXT NOT NULL);
      CREATE TABLE optouts(address TEXT PRIMARY KEY,created TEXT NOT NULL);
      INSERT INTO campaigns VALUES('campaign-1','created','{"id":"campaign-1","report":{"legacy":true}}');
      INSERT INTO leads VALUES('lead-1','created','updated','{"id":"lead-1","email":"keep@example.org"}');
      INSERT INTO jobs VALUES('job-1','campaign-1','failed',1,'safe','created','updated');
      INSERT INTO analytics_events VALUES('event-1','lead_created','campaign-1','lead-1','imported','created','{"keep":true}');
      INSERT INTO integration_config VALUES('HubSpot','{"keep":"mapping"}','updated');
      INSERT INTO optouts VALUES('stop@example.org','created');
    """)
    migrate(connection)
    migrate(connection)
    workspace = connection.execute("SELECT id FROM workspaces WHERE id='__legacy_workspace__'").fetchone()
    assert workspace == ("__legacy_workspace__",)
    for table, identity in (("campaigns", "campaign-1"), ("leads", "lead-1"), ("jobs", "job-1"), ("analytics_events", "event-1")):
        row = connection.execute(f"SELECT workspace_id FROM {table} WHERE id=?", (identity,)).fetchone()
        assert row == ("__legacy_workspace__",)
    assert connection.execute("SELECT data FROM campaigns WHERE id='campaign-1'").fetchone()[0] == '{"id":"campaign-1","report":{"legacy":true}}'
    assert connection.execute("SELECT data FROM leads WHERE id='lead-1'").fetchone()[0] == '{"id":"lead-1","email":"keep@example.org"}'
    assert connection.execute("SELECT provider,data,workspace_id FROM integration_config").fetchone() == ("HubSpot", '{"keep":"mapping"}', "__legacy_workspace__")
    assert connection.execute("SELECT address,workspace_id FROM optouts").fetchone() == ("stop@example.org", "__legacy_workspace__")
    assert connection.execute("SELECT count(*) FROM schema_migrations").fetchone() == (2,)
    connection.close()


def test_migration_from_partial_legacy_schema_preserves_rows_and_foreign_keys(tmp_path):
    connection = sqlite3.connect(tmp_path / "partial.sqlite3")
    connection.execute("CREATE TABLE campaigns(id TEXT PRIMARY KEY,created TEXT NOT NULL,data TEXT NOT NULL)")
    connection.execute("INSERT INTO campaigns VALUES('old-campaign','created','{\"keep\":true}')")
    connection.commit()
    migrate(connection)
    migrate(connection)
    assert connection.execute("SELECT data,workspace_id FROM campaigns WHERE id='old-campaign'").fetchone() == ('{"keep":true}', '__legacy_workspace__')
    assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    assert connection.execute("SELECT version FROM schema_migrations ORDER BY version").fetchall() == [(1,), (2,)]
    connection.close()