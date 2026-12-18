# Adople AI Campaign Studio

A complete React and TypeScript frontend with a Python FastAPI backend. Built from the supplied campaign-agent brief, including the fictional Kovai Flowtech Pumps example.

## Run on Windows

Requires Python 3.11 or later. Extract the ZIP and double-click `Start-Windows.cmd`, or run `python start.py`. The launcher installs pinned Python packages in a project virtual environment on first use, starts FastAPI on `127.0.0.1:8000` and opens the browser. Use `python start.py --port 8080` for a different port. Install Python 3.11 or later if the `python` command is missing.

## Stage 2 marketing intelligence

Stage 2 adds company and competitor findings, directional customer pain points and buying triggers,
objections, customer language hypotheses, audience segmentation, and a structured strategy covering
positioning, value propositions, messaging, pain-point mapping, competitive positioning, content pillars,
campaign angles, calls to action, and priorities. Recommendations include a rationale and references
to the report findings that motivated them. Findings are labelled **Sourced fact**, **Assumption**, or
**Unknown**. Recommendations are always proposals requiring review.

The report also includes deterministic quality warnings for missing research categories, weak or invalid
citations, lexical overlap failures, duplicates, possible contradictions, relevance, empty strategy
sections, and recommendations without linked findings. These checks are structural or lexical only:
they do **not** establish that a source semantically supports a claim, that public evidence is current,
or that online customer comments represent a market. Human review is required before relying on any
claim or recommendation.

## Stage 3 lead register

The Leads workspace supports manual records, search/status filters, campaign association, validated CSV
import with per-row errors and duplicate reporting, CSV/JSON export, and lead detail editing/deletion.
Scoring is a transparent heuristic with factor explanations; it is not a validated prediction. Unknown
fields receive no points. Brief-based discovery supplies only unverified role research prompts, never
fabricated people, companies, email addresses, or phone numbers. Review references and independently
verify details before use. Lead records are scoped to the authenticated workspace.

## Stage 4 reliability and security status

Accounts use Argon2id password hashes, opaque server-side sessions, HttpOnly session cookies, idle and
absolute expiration, revocable logout, and CSRF token validation on unsafe requests. Registration creates
a private owner workspace. Owners may add registered members; members cannot administer membership.
Campaigns, reports, research, leads, analytics events, jobs, integration settings and opt-outs are scoped
to the active workspace, including direct record IDs, exports, imports and background job updates. Legacy
rows are preserved byte-for-byte and assigned to an inaccessible-to-new-users legacy workspace; set
`LEGACY_WORKSPACE_OWNER_EMAIL` to explicitly grant a registered account owner access to those records.
Schema changes are tracked by ordered SQLite migrations. Claude execution still uses FastAPI
`BackgroundTasks`; this is **not a durable queue** and does not survive process loss as resumable work.

## Stage 5 provider status

The integrations screen exposes a HubSpot-oriented CRM field-mapping scaffold and explicit provider
status. No HubSpot or SMTP API adapter is active, credentials are not supplied, synchronization and
sending endpoints fail closed, and no provider success is fabricated. The existing approval/consent/
opt-out-gated email preview is for manual handoff only; it does not send. Provider delivery, opens and
clicks are not measured.

## Stage 6 measurement

Analytics aggregates actual SQLite lead records and recorded events. Qualification rate is qualified leads
divided by all leads created in the selected UTC period; customer conversion is leads marked Converted
divided by all leads created in that period. A zero denominator is unavailable, not 0%. Campaign/date
filters, source comparisons, events, and CSV/JSON reports are available. Imported metrics retain their
import source and timestamp. Email metrics require imported provider-attributed event records; no opens,
clicks, revenue, ROI, or delivery are inferred. Recommendations cite their data and mark sparse-data advice
as a hypothesis; they never change a campaign or spend automatically.


## Brief-only and optional Claude live research

Sample and brief-only planning work without an API key. Brief-only mode creates deterministic ideas from
the supplied brief, marks customer insights as assumptions, does not perform web research, and has no
external sources. It must not be presented as verified customer research.

To enable optional live research, copy `backend/.env.example` to `backend/.env`, set `ANTHROPIC_API_KEY`
and (optionally) `CLAUDE_MODEL`, then restart. Never commit or share the key. API usage is billed by
Anthropic. Live research requires a real public website, network access, model access, and Anthropic web
search availability. Research uses the Anthropic Messages API web-search tool (maximum five searches per
search turn, up to three turns); it does not scrape arbitrary sites or bypass access controls. Cited
public result URLs, titles and excerpts are retained with each report. URLs are validated as public
HTTP(S) addresses, not fetched again or verified for ownership, accuracy, freshness, or continued
availability. A valid URL and lexical excerpt overlap do not prove source authenticity or entailment.
Provider errors/timeouts are actionable and redact provider response details; malformed reports are
retried once and are not silently replaced with local output.

Customer insight may be unavailable from public sources. No customer quotation, survey statistic,
persona, or sample representativeness is inferred when none is cited. Limited online evidence is
directional only. Findings and strategy need human validation with actual customers and company staff.
Live research excludes personal contact details; existing consent, opt-out, approval, and manual
handoff restrictions remain in force. The app does not send, publish, schedule, buy, or execute campaigns.

## React development

Requires Node.js 20.19 or later. In `frontend/`, run `npm ci` and `npm run dev`. Vite serves port 5173 and proxies API calls to FastAPI on port 8000. Run FastAPI separately from `backend/` with `python -m uvicorn app.main:app --reload --host 127.0.0.1`. To rebuild the compiled website embedded in the backend, run `npm run build` in `frontend/`. The ZIP already includes the compiled website, so Python alone can run the delivered app.

## Included

Company, competitor and customer research; evidence labels and excerpts; marketing strategy and quality
warnings; ranked growth issues; citations and confidence labels; a four-week plan; proposed KPIs and
budget; keyword ideas; editable drafts; persistent reviews; SQLite history; print/PDF and JSON export;
reusable company briefs; an opt-out registry; and recipient-specific messaging previews. Campaign
channels include LinkedIn, Google Search, SEO, WhatsApp, Email, Instagram and YouTube.

Live mode calls Anthropic's Messages API with web search. Review all sources and claims. The sample uses fictional company information, names, metrics, product details and budget.

## Message handoffs

The app does not send, publish, schedule or buy. It creates one handoff preview for a manually selected, verified recipient. Email and WhatsApp previews require a consent record, approval of the plan and draft, sender details, a postal address and a fresh opt-out check. Users must verify destination, consent, claims, policy and local rules before manually delivering any message. Opt-out footers are added to previews, and unresolved placeholders block handoff.

## Protect the workspace

The service binds to loopback by default. Registration is available to users able to reach the service;
restrict network exposure appropriately. Set `COOKIE_SECURE=true` when serving over HTTPS, and set
`LEGACY_WORKSPACE_OWNER_EMAIL` only when intentionally assigning the pre-authentication database to a
known registered owner. The optional Docker Compose configuration binds to loopback and stores SQLite
data in a persistent volume.

## Checks

Run backend tests from the root with `python -m pytest -q backend/tests`. Run frontend TypeScript and
production checks from `frontend/` with `npm run check` and `npm run build`. Run the Playwright browser
workflow with `npm run test:e2e` after installing dependencies. Tests cover schema and evidence
validation, legacy saved reports, brief-only operation without credentials, mocked Claude errors/citations,
campaign persistence, customer insights and strategy, mobile layout, JSON/PDF export, approvals, consent,
opt-outs, and recipient-specific manual handoff. Real Claude verification requires valid user credentials
and is not implied by mocked provider tests.

## Evidence and quality review

- `sourced_fact` requires campaign-source references, valid source indexes and a retained excerpt. The
  backend applies a minimum excerpt length and lexical overlap heuristic as a basic quality gate.
- `assumption` identifies a hypothesis, brief-derived inference, or recommendation; sources are optional
  and assumptions must never be presented as verified facts.
- `unknown` records an explicit evidence gap. A finding may cite context sources, but that does not
  upgrade its status.
- Strategy recommendations are schema-labelled `assumption`, include a rationale and reference related
  findings. They are not verified outcomes or claims.
- Quality warnings identify possible problems for review. They do not perform natural-language
  entailment, verify source truth, deduplicate semantically, or establish statistical significance.
- Live competitor research is limited to three distinct competitors. When evidence cannot support a
  claim, prefer an unknown or omit it. Validate all sources and claims independently before approval.
