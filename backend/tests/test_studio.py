from copy import deepcopy
import json

from fastapi.testclient import TestClient
import httpx
import pytest

from app import claude
from app.main import app
from app.models import CHANNELS, Brief
from app.planner import SAMPLE, local_plan

HEADERS = {"X-Adople": "studio"}
BRIEF = {
    **SAMPLE.model_dump(),
    "company": "Example Tools",
    "website": "example.org",
    "industry": "Industrial tools",
    "goal": "Get qualified leads",
    "products": "Cutting tools",
    "channels": ["Email", "WhatsApp"],
    "market": "Chennai",
}
CONTACT = {
    "channel": "Email",
    "name": "Test Buyer",
    "address": "Test@example.org",
    "town": "Chennai",
    "source": "https://example.org/directory",
    "consent": True,
    "verified": True,
    "proof": "Fictional test record 33",
    "consent_date": "2024-01-01",
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ADOPLE_DB", str(tmp_path / "test.db"))
    monkeypatch.delenv("STUDIO_TOKEN", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with TestClient(app, headers=HEADERS) as c:
        yield c


def create(client, **changes):
    response = client.post("/api/runs", json={"mode": "local", "brief": {**BRIEF, **changes}})
    assert response.status_code == 201, response.text
    return response.json()


def post(client, run, path, status=200, **body):
    result = client.post(f"/api/runs/{run['id']}/{path}", json={"version": run["version"], **body})
    assert result.status_code == status, result.text
    return result.json()


def approve(client, run, item):
    return post(client, run, f"reviews/{item}", reviewer="Reviewer", decision="approved")


def test_sample_and_persistence(client):
    sample = client.get("/api/workspace").json()["runs"][0]
    assert sample["mode"] == "sample"
    r = client.get("/api/runs/" + sample["id"]).json()
    assert len(r["report"]["weeks"]) == len(r["report"]["metrics"]) == 4
    assert len(r["report"]["issues"]) == 5
    post(client, r, "recipients", 409, **CONTACT)
    r = approve(client, r, "plan")
    with TestClient(app) as other:
        assert other.get("/api/runs/" + r["id"]).json() == r


def test_channels_and_policy(client):
    r = create(client, channels=CHANNELS)
    assert create(client, channels=["Email", "Email"])["brief"]["channels"] == ["Email"]
    assert [d["channel"] for d in r["report"]["drafts"]] == CHANNELS
    assert not r["sources"]
    assert all(c["confidence"] == "To verify" for c in r["report"]["contacts"])
    assert list(create(client, channels=["SEO"])["reviews"]) == ["plan", "SEO"]
    for change in [
        {"website": "localhost"},
        {"website": "https://a:b@example.org"},
        {"channels": []},
        {"channels": ["Fake"]},
        {"policies": []},
        {"company": " "},
    ]:
        assert (
            client.post(
                "/api/runs", json={"mode": "local", "brief": {**BRIEF, **change}}
            ).status_code
            == 422
        )


def test_reviews_edits_stale_updates(client):
    v1 = create(client)
    post(client, v1, "reviews/Email", 422, decision="changes", reviewer="Me")
    r = post(client, v1, "reviews/Email", decision="changes", reviewer="Me", note="Update CTA")
    r = approve(client, r, "Email")
    post(client, v1, "reviews/plan", 409, decision="approved", reviewer="Me")
    post(client, r, "reviews/LinkedIn", 404, decision="approved", reviewer="Me")
    r = client.patch(
        f"/api/runs/{r['id']}/drafts/Email",
        json={"version": r["version"], "body": "Subject: New copy\n\nA new message."},
    ).json()
    assert r["reviews"]["Email"]["decision"] == "pending"
    assert len(r["events"]) == 3


@pytest.mark.parametrize(
    ("channel", "address", "stop"),
    [("Email", "test@example.org", "UNSUBSCRIBE"), ("WhatsApp", "+919999999999", "STOP")],
)
def test_verified_handoff_and_optout(client, channel, address, stop):
    r = create(client)
    details = {**CONTACT, "channel": channel, "address": address}
    for invalid in [
        {"consent": False},
        {"verified": False},
        {"proof": ""},
        {"consent_date": "2999-12-31"},
        {"address": "bad"},
    ]:
        post(client, r, "recipients", 422, **{**details, **invalid})
    r = post(client, r, "recipients", **details)
    args = {"recipient": r["recipients"][0]["id"], "sender": "Team", "postal": "42 Example Road"}
    post(client, r, "preview", 409, **args)
    r = approve(client, r, "plan")
    post(client, r, "preview", 409, **args)
    r = approve(client, r, channel)
    msg = post(client, r, "preview", **args)
    assert stop in msg["body"] and "{{" not in msg["body"] and "42 Example Road" in msg["body"]
    post(client, r, "handoff", 409, **args, digest="wrong", approved=True)
    result = post(client, r, "handoff", **args, digest=msg["digest"], approved=True)
    assert result["message"] == msg
    post(client, r, "handoff", 409, **args, digest=msg["digest"], approved=True)
    r = result["run"]
    client.post("/api/optouts", json={"address": address.upper()})
    post(client, r, "handoff", 409, **args, digest=msg["digest"], approved=True)
    post(client, create(client), "recipients", 409, **details)


def test_unknown_variables_block_release(client):
    r = post(client, create(client), "recipients", **CONTACT)
    r = client.patch(
        f"/api/runs/{r['id']}/drafts/Email",
        json={"body": "Subject: Test\n\nHi {{unknown}}", "version": r["version"]},
    ).json()
    r = approve(client, approve(client, r, "plan"), "Email")
    post(
        client,
        r,
        "preview",
        422,
        recipient=r["recipients"][0]["id"],
        sender="Team",
        postal="42 Road",
    )


def test_access(client, monkeypatch):
    assert (
        client.post("/api/sample", headers={"Origin": "https://other.example"}).status_code == 403
    )
    assert client.post("/api/sample", headers={"X-Adople": ""}).status_code == 403
    monkeypatch.setenv("STUDIO_TOKEN", "test-only")
    assert client.get("/api/workspace").status_code == 401
    assert (
        client.get("/api/workspace", headers={"Authorization": "Bearer test-only"}).status_code
        == 200
    )
    assert (
        client.get(
            "/api/workspace",
            headers={"Host": "invalid.example", "Authorization": "Bearer test-only"},
        ).status_code
        == 400
    )


def test_live_requires_key(client):
    assert client.post("/api/runs", json={"mode": "live", "brief": BRIEF}).status_code == 503


def test_live_with_mock_provider(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "mock")
    response = local_plan(Brief(**BRIEF)).model_dump()
    response["contacts"][0].update(
        name="Unsupported", confidence="Verified public", sources=[1, 999]
    )
    response["contacts"][1].update(name="Example Name", confidence="Verified public", sources=[1])
    original = httpx.Client
    calls = []

    def provider(request):
        data = json.loads(request.content)
        calls.append(data)
        if len(calls) == 1:
            return httpx.Response(200, json={"stop_reason": "pause_turn", "content": []})
        if len(calls) == 2:
            return httpx.Response(
                200,
                json={
                    "stop_reason": "end_turn",
                    "content": [
                        {
                            "type": "text",
                            "text": "Business directory",
                            "citations": [
                                {
                                    "type": "web_search_result_location",
                                    "title": "Team",
                                    "url": "https://example.org/team",
                                    "cited_text": "Example Name, Sales lead.",
                                }
                            ],
                        }
                    ],
                },
            )
        body = deepcopy(response)
        if len(calls) == 3:
            body["drafts"].pop()
        return httpx.Response(
            200, json={"content": [{"type": "tool_use", "name": "campaign_report", "input": body}]}
        )

    monkeypatch.setattr(
        claude.httpx, "Client", lambda **kwargs: original(transport=httpx.MockTransport(provider))
    )
    job = client.post("/api/runs", json={"mode": "live", "brief": BRIEF}).json()
    result = client.get("/api/runs/" + job["id"]).json()
    assert result["status"] == "ready"
    contacts = result["report"]["contacts"]
    assert contacts[0]["name"] == "Not found yet" and contacts[0]["sources"] == [1]
    assert contacts[1]["confidence"] == "Verified public"
    assert len(calls) == 4 and "tools" in calls[0]
    assert not any("mock" in json.dumps(x) for x in [job, result])


def test_live_error_not_silently_replaced(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "mock")
    monkeypatch.setattr(claude, "message", lambda *args, **kwargs: {"content": []})
    job = client.post("/api/runs", json={"mode": "live", "brief": BRIEF}).json()
    result = client.get("/api/runs/" + job["id"]).json()
    assert result["status"] == "failed" and "No cited" in result["error"]
    assert result["report"] is None
