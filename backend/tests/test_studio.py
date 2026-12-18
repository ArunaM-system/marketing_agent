from copy import deepcopy
import json

from fastapi.testclient import TestClient
import httpx
import pytest

from app import claude
from app import store
from app.main import app
from app.models import CHANNELS, Brief, ResearchFinding, Source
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



def test_sample_report_has_populated_assumption_labeled_stage2_content(client):
    run = client.get("/api/workspace").json()["runs"][0]
    assert run["mode"] == "sample"
    full_run = client.get(f"/api/runs/{run['id']}").json()
    report = full_run["report"]

    findings = report["research_findings"]
    categories = {finding["category"] for finding in findings}
    assert {"company", "competitor", "customer_pain_point", "buying_trigger",
            "objection", "customer_language", "marketing_strategy"} <= categories
    assert sum(finding["category"] == "competitor" for finding in findings) >= 2
    assert all(finding["evidence_status"] == "assumption" for finding in findings)
    assert all(finding["sources"] == [] for finding in findings)
    assert all("illustrative" in finding["statement"].lower()
               or "unresearched" in finding["statement"].lower()
               for finding in findings)

    customer_language = next(f for f in findings if f["category"] == "customer_language")
    assert "no customer quotation" in customer_language["statement"].lower()
    strategy = report["marketing_strategy"]
    assert strategy and all(strategy.values())
    assert all(
        item["evidence_status"] == "assumption"
        and item["rationale"]
        and item["finding_refs"]
        and all(1 <= ref <= len(findings) for ref in item["finding_refs"])
        for recommendations in strategy.values()
        for item in recommendations
    )
    warning_codes = {warning["code"] for warning in report["quality_warnings"]}
    assert not warning_codes & {
        "missing_company_research", "missing_competitor_research",
        "missing_customer_insights", "missing_strategy_section",
        "recommendation_without_findings", "invalid_recommendation_reference",
    }
    assert full_run["sources"] == []
    serialized = json.dumps(report).lower()
    assert "http://" not in serialized and "https://" not in serialized
    assert "[1]" not in serialized and "citation" not in serialized
    assert all(contact["name"] == "Not found yet" and contact["confidence"] == "To verify"
               for contact in report["contacts"])


def test_channels_and_policy(client):
    r = create(client, channels=CHANNELS)
    assert create(client, channels=["Email", "Email"])["brief"]["channels"] == ["Email"]
    assert [d["channel"] for d in r["report"]["drafts"]] == CHANNELS
    assert not r["sources"]
    assert all(c["confidence"] == "To verify" for c in r["report"]["contacts"])
    assert r["report"]["schema_version"] == 2
    assert all(
        finding["evidence_status"] == "assumption"
        for finding in r["report"]["research_findings"]
    )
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


def test_brief_only_research_contract_needs_no_claude_key(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    response = client.post("/api/runs", json={"mode": "local", "brief": BRIEF})
    assert response.status_code == 201
    run = response.json()
    assert run["mode"] == "local"
    assert run["status"] == "ready"
    assert run["report"]["schema_version"] == 2
    assert all(
        finding["evidence_status"] == "assumption"
        for finding in run["report"]["research_findings"]
    )
    assert run["sources"] == []


def test_legacy_saved_report_without_research_fields_remains_readable(client):
    run = create(client)
    with store.database() as db:
        saved = store.load(db, run["id"])
        saved["report"].pop("schema_version")
        saved["report"].pop("research_findings")
        store.save(db, saved)

    loaded = client.get(f"/api/runs/{run['id']}")
    assert loaded.status_code == 200
    assert loaded.json()["report"]["summary"] == run["report"]["summary"]
    assert "schema_version" not in loaded.json()["report"]
    assert "research_findings" not in loaded.json()["report"]


def test_research_findings_require_versioned_schema_and_valid_evidence():
    report = local_plan(Brief(**BRIEF)).model_dump()
    finding = {
        "category": "company",
        "subject": "Example Tools",
        "statement": "Example Tools offers industrial cutting tools for manufacturing.",
        "evidence_status": "sourced_fact",
        "sources": [1],
        "confidence": "High",
    }
    report["research_findings"] = [finding]
    report["marketing_strategy"] = {
        section: [dict(statement="Proposal", rationale="Test rationale", finding_refs=[1])]
        for section in report["marketing_strategy"]
    }
    validated = claude.Report.model_validate(report)
    source = Source(
        title="Products",
        url="https://example.org/products",
        excerpt="Example Tools offers industrial cutting tools for manufacturing.",
    )
    validated.check_research_evidence([source])

    for sources in (
        [],
        [source.model_copy(update={"excerpt": "  "})],
        [source.model_copy(update={"excerpt": "A completely unrelated excerpt."})],
    ):
        with pytest.raises(ValueError, match="source|excerpt|matching evidence"):
            validated.check_research_evidence(sources)
    invalid_ref = claude.Report.model_validate(
        {**report, "research_findings": [{**finding, "sources": [2]}]}
    )
    with pytest.raises(ValueError, match="unavailable source"):
        invalid_ref.check_research_evidence([source])

    with pytest.raises(Exception):
        claude.Report.model_validate({**report, "schema_version": 1})


def test_research_findings_are_bounded_to_three_competitors():
    report = local_plan(Brief(**BRIEF)).model_dump()
    base = {
        "category": "competitor",
        "statement": "Publicly verified direct competitor.",
        "evidence_status": "unknown",
        "sources": [1],
        "confidence": None,
    }
    report["research_findings"] = [
        {**base, "subject": name} for name in ("One", "Two", "Three")
    ]
    claude.Report.model_validate(report)
    with pytest.raises(Exception, match="at most three competitors"):
        claude.Report.model_validate(
            {**report, "research_findings": [*report["research_findings"], {**base, "subject": "Four"}]}
        )
    duplicate_subjects = claude.Report.model_validate(
        {**report, "research_findings": [
            {**base, "subject": "One"},
            {**base, "subject": " one "},
            {**base, "subject": "Two"},
            {**base, "subject": "Three"},
        ]}
    )
    assert len(duplicate_subjects.research_findings) == 4


def test_research_finding_labels_and_prompt_asset():
    with pytest.raises(Exception, match="at least one source"):
        ResearchFinding(
            category="company", subject="Example Tools", statement="Claim", evidence_status="sourced_fact"
        )
    no_confidence = ResearchFinding(
        category="company", subject="Example Tools", statement="Cutting tools", evidence_status="sourced_fact", sources=[1]
    )
    assert no_confidence.confidence is None
    sourced_unknown = ResearchFinding(
        category="company", subject="Example Tools", statement="Unknown claim", evidence_status="unknown", sources=[1]
    )
    assert sourced_unknown.sources == [1]
    assert "at most three direct competitors" in claude.RESEARCH_GUIDANCE


def test_customer_insights_and_strategy_are_in_brief_only_report(client):
    run = create(client)
    report = run["report"]
    assert report["schema_version"] == 2
    assert {f["category"] for f in report["research_findings"]} >= {
        "customer_pain_point", "buying_trigger", "objection", "customer_language", "marketing_strategy"
    }
    assert all(f["evidence_status"] == "assumption" and not f["sources"] for f in report["research_findings"])
    assert all("quotation" in f["statement"].lower() or "quote" in f["statement"].lower()
               for f in report["research_findings"] if f["category"] == "customer_language")
    strategy = report["marketing_strategy"]
    assert all(strategy.values())
    assert all(
        recommendation["evidence_status"] == "assumption"
        and recommendation["rationale"]
        and recommendation["finding_refs"]
        for recommendations in strategy.values()
        for recommendation in recommendations
    )


def test_strategy_and_customer_evidence_references_are_validated():
    report_data = local_plan(Brief(**BRIEF)).model_dump()
    report = claude.Report.model_validate(report_data)
    report.check_report_quality([])

    bad_strategy = deepcopy(report_data)
    bad_strategy["marketing_strategy"]["positioning"][0]["finding_refs"] = [999]
    with pytest.raises(ValueError, match="unavailable research finding"):
        claude.Report.model_validate(bad_strategy).check_report_quality([])

    incomplete = deepcopy(report_data)
    incomplete["marketing_strategy"]["content_pillars"] = []
    with pytest.raises(ValueError, match="incomplete.*content_pillars"):
        claude.Report.model_validate(incomplete).check_strategy_completeness()


def test_customer_sourced_findings_require_real_campaign_source_excerpt():
    data = local_plan(Brief(**BRIEF)).model_dump()
    data["research_findings"] = [{
        "category": "customer_pain_point",
        "subject": "Industrial tool buyers",
        "statement": "Buyers compare industrial cutting tools for precision and durability.",
        "evidence_status": "sourced_fact",
        "sources": [1],
        "confidence": "Medium",
    }]
    data["marketing_strategy"] = {
        section: [dict(statement="Proposal", rationale="Test rationale", finding_refs=[1])]
        for section in data["marketing_strategy"]
    }
    report = claude.Report.model_validate(data)
    source = Source(
        title="Buyer guide", url="https://example.org/guide",
        excerpt="Industrial cutting tools help buyers compare precision and durability for each application.",
    )
    report.check_report_quality([source])
    with pytest.raises(ValueError, match="too short"):
        report.check_research_evidence([source.model_copy(update={"excerpt": "Tools."})])
    with pytest.raises(ValueError, match="unavailable source"):
        report.check_research_evidence([])


def test_quality_report_flags_missing_research_relevance_and_unlinked_strategy():
    report = claude.Report.model_validate(local_plan(Brief(**BRIEF)).model_dump())
    report.research_findings = []
    report.marketing_strategy.positioning[0].finding_refs = []
    warnings = report.quality_report([], Brief(**BRIEF))
    codes = {warning["code"] for warning in warnings}
    assert {"missing_company_research", "missing_competitor_research", "missing_customer_insights", "recommendation_without_findings"} <= codes

    report.research_findings = [
        ResearchFinding(category="company", subject="Unrelated Moon Resort", statement="A distant resort.", evidence_status="unknown"),
        ResearchFinding(category="company", subject="Unrelated Moon Resort", statement="A distant resort.", evidence_status="unknown"),
    ]
    codes = {warning["code"] for warning in report.quality_report([], Brief(**BRIEF))}
    assert "review_finding_relevance" in codes and "duplicate_findings" in codes


def test_every_finding_source_reference_is_checked_and_quality_checks_flag_weak_evidence():
    data = local_plan(Brief(**BRIEF)).model_dump()
    data["research_findings"][0]["sources"] = [2]
    report = claude.Report.model_validate(data)
    with pytest.raises(ValueError, match="unavailable source"):
        report.check_research_evidence([])

    data["research_findings"][0]["sources"] = [1]
    data["research_findings"][0]["evidence_status"] = "sourced_fact"
    data["research_findings"][0]["statement"] = "Some claim unrelated to a valid text passage."
    report = claude.Report.model_validate(data)
    source = Source(title="Public page", url="https://example.org/about", excerpt="A sufficiently long excerpt with unrelated public details.")
    codes = {warning["code"] for warning in report.quality_report([source], Brief(**BRIEF))}
    assert "lexical_support_check_failed" in codes

    data["research_findings"][0]["statement"] = "Example Tools offers cutting tools in Chennai market."
    report = claude.Report.model_validate(data)
    short_source = source.model_copy(update={"excerpt": "Tools."})
    codes = {warning["code"] for warning in report.quality_report([short_source], Brief(**BRIEF))}
    assert "weak_source_excerpt" in codes


def test_quality_report_detects_possible_contradictions_without_claiming_proof():
    data = local_plan(Brief(**BRIEF)).model_dump()
    data["research_findings"] = [
        {"category": "company", "subject": "Example Tools", "statement": "Example Tools serves Chennai customers.", "evidence_status": "assumption"},
        {"category": "company", "subject": "Example Tools", "statement": "Example Tools does not serve Chennai customers.", "evidence_status": "sourced_fact", "sources": [1]},
    ]
    report = claude.Report.model_validate(data)
    warnings = report.quality_report([
        Source(title="About", url="https://example.org/about", excerpt="Example Tools information unavailable in this test excerpt.")
    ], Brief(**BRIEF))
    assert "possible_contradiction" in {warning["code"] for warning in warnings}


def test_report_finding_limit_prevents_excessive_ai_output():
    report = local_plan(Brief(**BRIEF)).model_dump()
    report["research_findings"] = [
        {"category": "customer_pain_point", "subject": f"Audience {i}", "statement": "Directional hypothesis.", "evidence_status": "assumption"}
        for i in range(37)
    ]
    with pytest.raises(Exception):
        claude.Report.model_validate(report)


def test_legacy_report_defaults_new_customer_strategy_sections():
    legacy = local_plan(Brief(**BRIEF)).model_dump()
    legacy.pop("marketing_strategy")
    legacy.pop("research_findings")
    report = claude.Report.model_validate(legacy)
    assert report.research_findings == []
    assert not any(report.marketing_strategy.model_dump().values())


def test_research_retries_incomplete_strategy_output(monkeypatch):
    monkeypatch.setattr(claude, "discover", lambda *_: ([{"text": "Research", "sources": [1]}], [
        claude.Source(title="Company", url="https://example.org/team", excerpt="Example team is a company.")
    ]))
    valid = local_plan(Brief(**BRIEF)).model_dump()
    invalid = deepcopy(valid)
    invalid["marketing_strategy"]["priorities"] = []
    responses = iter([invalid, valid])
    monkeypatch.setattr(
        claude,
        "message",
        lambda *args, **kwargs: {
            "content": [{"type": "tool_use", "name": "campaign_report", "input": next(responses)}]
        },
    )
    report, _ = claude.research(Brief(**BRIEF), lambda _: None, None)
    assert report.marketing_strategy.priorities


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


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (400, "rejected the research request"),
        (401, "rejected the API key"),
        (403, "denied access"),
        (429, "rate limit"),
        (503, "temporarily unavailable"),
    ],
)
def test_claude_provider_errors_are_actionable_and_redacted(monkeypatch, status, expected):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-secret-key")

    def respond(request):
        return httpx.Response(status, json={"error": {"message": "private provider detail"}})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(claude.ResearchError, match=expected) as error:
            claude.message(client, messages=[])

    assert "test-secret-key" not in str(error.value)
    assert "private provider detail" not in str(error.value)


def test_claude_missing_key_has_configuration_guidance(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(claude.ResearchError, match="not configured"):
        claude.message(None, messages=[])


def test_claude_provider_timeout_is_actionable(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-secret-key")

    def timeout(request):
        raise httpx.ReadTimeout("private timeout detail", request=request)

    with httpx.Client(transport=httpx.MockTransport(timeout)) as client:
        with pytest.raises(claude.ResearchError, match="timed out") as error:
            claude.message(client, messages=[])

    assert "test-secret-key" not in str(error.value)
    assert "private timeout detail" not in str(error.value)


def test_research_progress_stays_monotonic_across_report_retry(monkeypatch):
    monkeypatch.setattr(claude, "discover", lambda *_: ([{"text": "Research", "sources": [1]}], [
        claude.Source(title="Company", url="https://example.org/team", excerpt="Example team")
    ]))
    valid = local_plan(Brief(**BRIEF)).model_dump()
    invalid = deepcopy(valid)
    invalid["drafts"].pop()
    responses = iter([invalid, valid])
    monkeypatch.setattr(
        claude,
        "message",
        lambda *args, **kwargs: {
            "content": [{"type": "tool_use", "name": "campaign_report", "input": next(responses)}]
        },
    )
    progress = []

    report, sources = claude.research(Brief(**BRIEF), progress.append, None)

    assert report.drafts
    assert len(sources) == 1
    assert progress == sorted(progress)
    assert progress[-1] == 5
    assert progress.count(5) == 1


def test_invalid_report_after_retries_never_reports_completion(monkeypatch):
    monkeypatch.setattr(claude, "discover", lambda *_: ([{"text": "Research", "sources": [1]}], [
        claude.Source(title="Company", url="https://example.org/team", excerpt="Example team")
    ]))
    invalid_response = {"content": "not a list"}
    monkeypatch.setattr(claude, "message", lambda *args, **kwargs: invalid_response)
    progress = []

    with pytest.raises(claude.ResearchError, match="valid campaign report"):
        claude.research(Brief(**BRIEF), progress.append, None)

    assert progress == [2, 3, 4]
    assert progress == sorted(progress)


def test_malformed_source_citation_has_safe_actionable_error(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-secret-key")
    payload = {
        "content": [
            {
                "type": "text",
                "text": "Research",
                "citations": [{"type": "web_search_result_location", "url": "not a public URL"}],
            }
        ],
        "stop_reason": "end_turn",
    }
    with httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload))
    ) as client:
        with pytest.raises(claude.ResearchError, match="malformed source citation") as error:
            claude.discover(client, Brief(**BRIEF))

    assert "test-secret-key" not in str(error.value)


def test_live_run_persists_safe_timeout_message(client, monkeypatch):
    secret = "test-secret-key"
    monkeypatch.setenv("ANTHROPIC_API_KEY", secret)

    def timeout(*args, **kwargs):
        raise claude.ResearchError("Claude research timed out. Check your connection and retry.")

    monkeypatch.setattr(claude, "research", timeout)
    job = client.post("/api/runs", json={"mode": "live", "brief": BRIEF}).json()
    result = client.get("/api/runs/" + job["id"]).json()

    assert result["status"] == "failed"
    assert "timed out" in result["error"]
    assert secret not in json.dumps(result)
    assert result["step"] == 1


def test_unexpected_live_failure_is_actionable_without_exception_details(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-secret-key")
    monkeypatch.setattr(
        claude,
        "research",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("private provider payload")),
    )

    job = client.post("/api/runs", json={"mode": "live", "brief": BRIEF}).json()
    result = client.get("/api/runs/" + job["id"]).json()

    assert result["status"] == "failed"
    assert "unexpected error" in result["error"]
    assert "campaign ID" in result["error"]
    assert "private provider payload" not in json.dumps(result)
    assert "test-secret-key" not in json.dumps(result)
