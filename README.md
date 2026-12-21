# Adople AI Campaign Studio

A complete React and TypeScript frontend with a Python FastAPI backend. Built from the supplied campaign-agent brief, including the fictional Kovai Flowtech Pumps example.

## Run on Windows

Requires Python 3.11 or later. Extract the ZIP and double-click `Start-Windows.cmd`, or run `python start.py`. The launcher installs pinned Python packages in a project virtual environment on first use, starts FastAPI on `127.0.0.1:8000` and opens the browser. Use `python start.py --port 8080` for a different port. Install Python 3.11 or later if the `python` command is missing. Sign in or create a workspace account at first launch; demo/sample data is stored in that authenticated local workspace. For setup without the launcher, from the project root use `python -m pip install -r backend/requirements.txt`, then `python start.py`.

## Client demo quick start

1. Run `python start.py`, sign in, and create a **new workspace** named `Client Demo`. Keep the service on loopback. Use this clean workspace to keep demo records separate.
2. Open **How it works** and select **Show fictional sample run**. Explain that the sample is fictional and its insights are labelled assumptions. Create another campaign with **New campaign → Brief only** to demonstrate campaign generation without a live research/API call. Approve the plan and selected drafts to show the review flow.
3. Open **Integrations** and select **Create fictional demo data** under MOCK HubSpot. This creates three idempotent fictional leads using reserved `.test` email addresses, marks them SYNTHETIC DEMO ONLY with no consent, and syncs them to the local MOCK contact list. Click **View MOCK contacts** or **View MOCK contacts · 3**. No HubSpot call is made; this action does not create real contacts or authorize email.
4. Open **Leads** to show fictional company records, heuristic scores, verification labels, and MOCK sync status. Explain that the score is a transparent heuristic, not a validated prediction. Show CSV/JSON export if useful; the demo records have no consent and must not be contacted.
5. Open **Analytics**, choose the demo campaign if applicable, and set the UTC date range to include today. Show lead counts, source, recorded activity, and CSV/JSON exports. Empty conversions are expected until demo lead statuses are changed; do not present synthetic metrics as real campaign results.
6. For a **live Brevo test only**, use a mailbox you control and click **Send Test Email** on Integrations. This sends a real email. For campaign email, use a separate real recipient only with valid permission and after previewing and explicitly approving the exact message. Never use `.test` demo contacts, sample data, or client details for live sends. Check Brevo **Transactional → Email → Logs**; accepted does not mean delivered.
7. Demonstrate **Opt-outs** using a separate synthetic address such as `stop@example.test`; show that future sends to an opted-out address are blocked. Do not use a real client address unless they request it. Reset for another audience by using another workspace; do not delete the SQLite database unless intentionally erasing all local workspaces and records.

For optional live research, configure an Anthropic key as described below; it is billed usage, is not needed for the walkthrough, and should not be enabled without explicit approval. HubSpot remains MOCK; Brevo email setup is described below.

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

## MOCK CRM and Brevo email integrations

HubSpot remains local **MOCK** mode. Transactional email can be sent through Brevo after explicit
approval of the exact preview. The app does not implement delivery webhooks, so provider acceptance
must not be interpreted as delivery.

Qualified leads (status `Qualified`, heuristic score ≥65, valid email) can be upserted into a local,
workspace-isolated mock contact list matched by normalized email. Create/update sync status and retries
are recorded as **MOCK** activity. Email previews use the human-reviewed plan/draft workflow, exact
content digest, recipient verification, recorded consent and current workspace opt-out checks. An owner
must explicitly approve the exact preview before sending. Duplicate attempts are blocked, including
ambiguous timeouts; check Brevo activity before any manual resend. Provider acceptance does not confirm
delivery, and delivery/open/click webhooks are not implemented. Authentication, CSRF protection, and
workspace isolation apply to every integration route.

Copy `backend/.env.example` to `backend/.env` and set `BREVO_API_KEY`, `BREVO_FROM_EMAIL`, and optionally
`BREVO_FROM_NAME` to enable live email. Authenticate the sender domain and verify the sender in Brevo
first. The key is read only by the backend; never place it in frontend variables or commit it. The
Integrations screen's test-email action sends a real message. Sending requires an owner account, an
approved exact preview, verified recipient/consent attestations, and a fresh workspace opt-out check.
Retries are blocked after any provider attempt because a timeout can occur after Brevo accepted a
message; check Brevo activity before any manual resend. Replies containing UNSUBSCRIBE must be monitored
and added to workspace opt-outs. Delivery/open/click webhook ingestion is not implemented. Continue to
set `SESSION_SECRET_KEY` for authenticated production sessions. `ANTHROPIC_API_KEY` is optional and used
only for separate live research.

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

The app does not send, publish, schedule or buy. It creates one handoff preview for a manually selected recipient with user-recorded identity and consent attestations. Those attestations and their entered sources are not independently verified by the app and do not establish legal consent or compliance. Email and WhatsApp previews require the recorded attestations, approval of the plan and draft, sender details, a postal address and a fresh workspace opt-out check. Users remain responsible for independently checking destination, consent evidence, claims, policy and local rules before any manual delivery. Opt-out footers are added to previews, and unresolved placeholders block handoff.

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
