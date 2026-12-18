# Campaign Studio: Complete Technical Assessment and Implementation Roadmap

**Assessment date:** 16 December 2026  
**Scope:** The active, top-level project at `C:\Users\AdopleAI\Downloads\Adople_AI_Campaign_Studio`, its supplied project documentation, the supplied proof-of-concept PDF, and the 11 repositories named in the supplied GitHub assessment.  
**Code changes:** None. This document is the requested deliverable; no application source was intentionally changed.

## 1. Executive summary

Adople AI Campaign Studio is a local-first campaign-planning and review web application. A marketer enters a company brief and receives either a deterministic brief-only plan or, when configured, an AI-generated research report using Anthropic's Messages API and web search. The report contains a company summary, growth hypotheses, suggested contacts, a four-week plan, proposed KPIs and budget, keywords, and channel-specific drafts. Reviewers can approve or request changes. Email and WhatsApp have an additional recipient-specific preview and manual handoff approval.

The current top-level code is a credible, tested proof of concept for the workflow shown in the supplied PDF. It is **not** a production marketing execution platform and should not be described as one: it does not send messages, publish content, schedule campaigns, buy ads, sync with a CRM, ingest campaign results, or calculate realized ROI.

### Recommendation

1. **Continue the top-level Campaign Studio as the product foundation.** It already has the desired web UX, report model, persistence, approval workflow, and test coverage.
2. **Use Agency-in-a-BOX for workflow and prompt inspiration, not as the application foundation.** It is a Claude Code prompt/workflow system rather than a deployable service with a web UI, API, tenant model, and integrated delivery adapters.
3. **Borrow specialist ideas selectively:** OpenGTM for lead discovery/ICP/AEO, AgentSDR for operational lead records and channel concepts, and Crynge for policy-aware budget operations. None is a drop-in replacement for the product in the PDF.
4. **Canonicalize the source before feature work.** The workspace contains a second, nested `Adople_AI_Campaign_Studio (1)` project with an Azure OpenAI variant and different behavior. The top-level directory has no `.git` metadata. Establish a version-controlled canonical root and explicitly decide whether to retain Claude, Azure OpenAI, or provider abstraction.

## 2. Product overview

### Purpose and users

The product is intended to help a small business, marketing team, or agency move from a company brief to a reviewable campaign proposal without immediately authorizing publication or spend.

Likely users:

- Business owners and marketing leads who supply the company context, goal, market, brand voice, and channels.
- Campaign operators who inspect research and edit drafts.
- Managers who approve the plan, proposed budget, and individual channel drafts.
- Sales or compliance reviewers who verify contact sources, recipient records, consent evidence, and opt-outs.

### Inputs

The brief form in [`frontend/src/BriefForm.tsx`](frontend/src/BriefForm.tsx) captures:

- Required company name, public website, industry, and target market.
- Optional products/services and goal or pain point.
- Selected channels: LinkedIn, Google Search, SEO, WhatsApp, Email, Instagram, and YouTube.
- One of four preset brand voices.
- One or more policy labels: DPDP, GDPR, and CAN-SPAM.
- Run mode: sample, brief-only, or Claude research (if the API key is configured).

Backend validation and report types are in [`backend/app/models.py`](backend/app/models.py). The backend constrains string lengths, restricts channel/mode/policy names, normalizes websites, removes duplicate channel/policy selections, and validates report structure.

### Workflow and outputs

1. **Brief:** User describes the company, audience/market, products, goals, channels, and voice.
2. **Research or local planning:** Sample mode loads fictional demonstration data. Brief-only mode uses deterministic Python templates. Live mode uses Claude web search and structured report generation.
3. **Diagnose:** Report includes a summary, audience, ranked growth issues, evidence/actions, and research sources where available.
4. **Map contacts:** The report suggests decision-maker roles/names and provides confidence labels and source references. It does not provide verified email/phone contact enrichment.
5. **Plan:** The report provides four weeks of tasks, proposed budget, and proposed success measures.
6. **Draft:** It generates one draft for each selected channel and keywords.
7. **Review:** A named reviewer approves or requests changes for the plan and each draft. Editing a draft resets that draft's approval.
8. **Manual handoff:** Email and WhatsApp can be previewed for one selected recipient at a time after the plan and draft are approved. Placeholders must resolve; an opt-out footer is appended; an exact-message confirmation is recorded. The app does not deliver the message.
9. **Reuse/export:** A saved brief can be reused for another run; reports can be printed/saved as PDF or exported as JSON.

Expected business benefits are faster campaign preparation, a consistent review trail, source-aware research, reusable company briefs, and fewer accidental direct-message handoffs. Actual campaign performance, conversion, cost, and ROI are not measured by the current application.

## 3. Existing architecture and modules

### Architecture

```text
Browser: React + TypeScript + Vite-built static UI
        |
        | /api requests (X-Adople header; optional bearer workspace token)
        v
FastAPI application
  |-- sample and local deterministic planner
  |-- live Claude Messages API + web_search tool
  |-- Pydantic validation / citation and contact checks
  |-- review, recipient, opt-out, and manual handoff endpoints
  v
SQLite database: campaigns JSON documents + opt-outs
```

In live mode, FastAPI creates a campaign record, schedules a Starlette/FastAPI `BackgroundTasks` function, and the React UI polls for status. Research uses Anthropic web search; a second structured tool call returns the report. The report is validated and persisted. There is no multi-agent runtime, durable worker queue, or long-term AI memory system.

### Backend modules

| Module | Responsibility | Current boundary |
|---|---|---|
| [`backend/app/main.py`](backend/app/main.py) | FastAPI app, middleware, startup/sample seeding, workspace/run APIs, live run orchestration, edit/review APIs, static UI mounting | Live work runs in-process. No health endpoint, campaign-delete route, user/tenant model, or durable queue. |
| [`backend/app/claude.py`](backend/app/claude.py) | Anthropic Messages API client, web-search discovery, citations, structured `campaign_report` call, response validation and retry | Real API calls were not made during this assessment; tests use a mock transport. |
| [`backend/app/planner.py`](backend/app/planner.py) | Fictional sample and deterministic brief-only report/draft generation | Template-based planner, not an autonomous or evidence-backed research engine. |
| [`backend/app/models.py`](backend/app/models.py) | Pydantic request/report schemas, channel/policy types, website validation, review constraints | Policy labels are validated as data but do not implement a legal policy engine. |
| [`backend/app/outreach.py`](backend/app/outreach.py) | Recipient and opt-out validation, preview personalization, footer, digest and manual handoff record | No email/WhatsApp provider or delivery endpoint. Consent/verification are operator assertions plus entered evidence, not independently verified. |
| [`backend/app/store.py`](backend/app/store.py) | SQLite schema, JSON persistence, version checks, campaign initialization and summaries | Two tables only; campaign reports are JSON blobs. No migrations, retention, deletion, or backup logic. |

### Frontend modules

| Module | Responsibility |
|---|---|
| [`frontend/src/main.tsx`](frontend/src/main.tsx) | App navigation, campaign/approval lists, polling, settings/help/history/export dialogs, optional token prompt. |
| [`frontend/src/BriefForm.tsx`](frontend/src/BriefForm.tsx) | Brief inputs, channel/policy controls, run mode and run initiation. |
| [`frontend/src/Report.tsx`](frontend/src/Report.tsx) | Report tabs, sources, contacts, plan, KPIs/budget, draft editing and review dialogs. |
| [`frontend/src/Outreach.tsx`](frontend/src/Outreach.tsx) | Opt-out list, recipient entry, and recipient-specific message preview/approval. |
| [`frontend/src/core.ts`](frontend/src/core.ts) | TypeScript API/report types, API fetch wrapper, statuses and export helpers. |
| [`frontend/src/shared.tsx`](frontend/src/shared.tsx) | Shared modal, channel/status, error, empty-state and SVG components. |
| [`frontend/src/studio.css`](frontend/src/studio.css) | Styling, responsive breakpoints, and print layout. |

### API surface actually present

All routes are under `/api`.

| Method and route | Function |
|---|---|
| `GET /workspace` | Lists campaign summaries, channels, and whether Claude is configured. |
| `GET /runs/{key}` | Returns a full stored campaign/report. |
| `POST /sample` | Creates the fictional sample campaign. |
| `POST /runs` | Creates a brief-only or live Claude campaign. |
| `PATCH /runs/{key}/drafts/{channel}` | Edits a draft and resets its review. |
| `POST /runs/{key}/reviews/{item}` | Approves, reopens, or requests changes for plan/draft. |
| `GET /optouts` / `POST /optouts` | Lists/adds normalized blocked destinations. |
| `POST /runs/{key}/recipients` | Records a verified/consented recipient assertion and evidence. |
| `POST /runs/{key}/preview` | Revalidates consent/opt-out/approval and returns a personalized preview. |
| `POST /runs/{key}/handoff` | Revalidates the preview digest and records manual approval. |

Not present: campaign deletion, opt-out removal, contact import, CRM sync, send/publish/schedule, analytics ingestion, or API health/readiness endpoints.

### Database and processing

[`backend/app/store.py`](backend/app/store.py) creates:

- `campaigns(id, created, data)`: a whole campaign/report serialized as JSON.
- `optouts(address, created)`: workspace-wide destination block entries.

No separate normalized records exist for users, workspaces, contacts, consent events, approvals, messages, channel accounts, KPI observations, or background jobs. Version checks are used to reject stale review/edit/handoff requests.

## 4. Technology stack and configuration

| Area | Actual technology/configuration |
|---|---|
| Frontend | React 18.3, TypeScript 5.9, Vite 6.4, Lucide icons, Geist font; strict TypeScript config. |
| Frontend tests | Playwright 1.56 browser workflow. `npm run build`, `npm run check`, and `npm run test:e2e` are defined in [`frontend/package.json`](frontend/package.json). |
| Backend | Python/FastAPI 0.141, Pydantic 2.13, HTTPX 0.28, Uvicorn 0.52, python-dotenv. Runtime pins are in [`backend/requirements.txt`](backend/requirements.txt). |
| Backend tests | pytest is allowed by `backend/requirements-dev.txt` as `pytest>=8,<10`; no exact dev lock is supplied. |
| AI | Anthropic Messages API; default `CLAUDE_MODEL=claude-sonnet-4-6`; Anthropic web-search tool. Brief-only mode needs no API key. |
| Data | SQLite, default relative `data/adople.sqlite3`; `ADOPLE_DB` can override. Docker sets `/data/adople.sqlite3`. |
| Local run | [`start.py`](start.py) requires Python 3.11+, creates/reuses `.venv`, starts on `127.0.0.1:8000`, and opens a browser. |
| Frontend build | [`frontend/vite.config.ts`](frontend/vite.config.ts) proxies `/api` to port 8000 and builds into `backend/static` with `emptyOutDir: true`. |
| Container | [`Dockerfile`](Dockerfile) uses `python:3.13-slim`, runs as a non-root `studio` user, and serves Uvicorn on `0.0.0.0:8000`. [`compose.yaml`](compose.yaml) publishes on `127.0.0.1:8000` and mounts a persistent SQLite volume. |
| Secrets | [`backend/.env.example`](backend/.env.example) contains `ANTHROPIC_API_KEY`, `CLAUDE_MODEL`, optional `STUDIO_TOKEN`, and optional DB path. The top-level `backend/.env` was absent and the Anthropic key was not present in the process environment during inspection. |

There are no CRM, email, WhatsApp, social, advertising, analytics, publishing, Google Sheets, or external lead-enrichment credentials/adapters in the top-level project.

## 5. Current status: implemented, partial, mocked, missing

### Fully implemented and exercised

- Sample campaign creation and application startup seeding.
- Brief validation, supported channel selection, and deterministic local planning.
- Structured campaign output: summary, issues, contacts/roles, four weeks, measures, budget, drafts, and keywords.
- SQLite persistence and reloading.
- Plan/draft review decisions, reviewer notes, optimistic version checks, and approval reset after draft edits.
- Recipient assertions, source/proof fields, consent/verified flags, placeholder substitution, exact-preview digest, opt-out blocking, and manual handoff record.
- Print/PDF and JSON export.
- Responsive layout checks and the sample-to-local-campaign approval/handoff browser flow.

### Implemented but only mocked or not live-verified

- Anthropic authentication, actual Claude model response, real web-search access, live citations, account quota, and API error behavior.
- Docker image build/run and Compose volume behavior.
- Real external delivery integrations (none exist, so they cannot be classified as configured).

The backend tests do exercise the Claude path using a mock HTTP transport, including citations, structured output validation, and an error case. This is useful contract testing, but it does not prove the live service configuration works.

### Partially implemented

- **Research quality:** cited web search is present, and unsupported issues can be relabeled as hypotheses. Search coverage, source diversity, freshness, reproducibility, and factual claim verification are not guaranteed.
- **Contact mapping:** suggested roles/names and confidence labels exist; no contact-provider enrichment, CRM record, or independent destination verification exists.
- **Approvals:** plan and drafts have review records; reviewers are free-text names, without identity, roles, workspace ownership, or signed audit attribution. Recipient lists and audiences are not a first-class approval object.
- **Consent/compliance:** recipient input requires evidence fields and true flags, and opt-outs block exact destinations. The application cannot validate the source or consent itself. Policy labels drive UI reminders but are not server-enforced rulesets.
- **Performance:** KPIs and targets are generated but not connected to actual spend, impressions, leads, conversions, or revenue.
- **Brand memory:** saved briefs can be reused, but there is no versioned brand guide, approval history for brand facts, or cross-campaign learning.

### Missing

- Actual sending, publishing, scheduling, ad spend, and delivery status.
- CRM and lead capture/import, lead lifecycle, and follow-up tasks.
- Search Console, Google Ads, GA4, Meta/LinkedIn and other reporting connectors.
- User registration/login, role-based access, tenant boundaries, and workspace administration.
- Durable job queue, retries/idempotency, rate limits, job cancellation, and worker monitoring.
- PostgreSQL or other production database, schema migration tooling, backups, retention, and supported deletion.
- Health/readiness endpoint, metrics, tracing, production alerting, CI/CD, and deployment runbook.
- A policy engine implementing jurisdiction/channel-specific consent and opt-out decisions.

## 6. Bugs, documentation mismatches, and technical risks

Severity is relative to the intended deployment. The local-only proof of concept is substantially safer than exposing the same defaults publicly.

| Priority | Finding | Evidence and impact | Recommended treatment |
|---|---|---|---|
| P0 before team development | **No Git repository at the active root; duplicate project exists.** | The inspected root has no `.git`. Nested `Adople_AI_Campaign_Studio (1)` is a separate Azure OpenAI variant with different APIs/UI. This risks losing work or combining incompatible provider/config behavior. | Create/version the canonical root; decide whether the nested copy is archived, removed by the owner, or selectively merged. Do not copy files blindly. |
| P1 before external exposure | **Optional shared token is not production authentication.** | `STUDIO_TOKEN` is optional in [`backend/app/main.py`](backend/app/main.py); the browser keeps it in `sessionStorage`. Without it, requests are protected only by loopback deployment and the non-secret `X-Adople` header. There are no users, roles, or tenant checks. | Keep loopback-only for local use. Before remote/multi-user deployment, require OIDC/session authentication, authorization on every record, workspace isolation, and identity-backed audit records. |
| P1 before external exposure | **Allowed hosts are development-only.** | `TrustedHostMiddleware` in [`backend/app/main.py`](backend/app/main.py) permits only `localhost`, `127.0.0.1`, and `testserver`. A normal production hostname/reverse proxy will be rejected unless deployment configuration changes. | Make host allow-list explicit and environment-configurable; test proxy/HTTPS setup. Do not simply allow every host. |
| P1 before execution features | **Consent and policy are not independently enforced.** | `Recipient` requires literal `consent=True` and `verified=True`, but these values come from the client. `proof`, `source`, and date are captured but not checked against an authority. `Brief.policies` is validated but is not used by backend handoff logic. | Treat these as user attestations. Add policy evaluation, proof references, revocation/history, and tests before sending integrations. Obtain legal review for applicable jurisdictions. |
| P1 before scale | **Live work is process-bound.** | `BackgroundTasks` in [`backend/app/main.py`](backend/app/main.py) runs Claude work within the API process. [`backend/app/store.py`](backend/app/store.py) converts interrupted jobs to failed on startup. A restart can abandon work; multiple workers cannot reliably coordinate jobs. | Add a durable queue and worker, persisted job state, retries, idempotency, cancellation, and restart/recovery tests. |
| P1 before scale | **SQLite and whole-report JSON are single-workspace storage.** | Two SQLite tables; no migrations or independent indexed report/contact/KPI records. `summaries()` reads and decodes every campaign document. Campaign count and polling cost grow without pagination/indexed summaries. Root connection setup has no WAL/busy timeout. | Use migrations and a production database (e.g., PostgreSQL); normalize high-value entities and paginate/filter summaries. Keep SQLite for local/test if useful. |
| P2 | **No supported data lifecycle management.** | Top-level API has no campaign-delete route, opt-outs cannot be removed through the top-level UI/API, and no retention/backup/restore procedure exists. Export intentionally omits recipients/events. | Define retention, subject/access requests, deletion semantics, backup/restore, and a reviewed administrative suppression-removal workflow. |
| P2 | **README test command does not work from the documented root.** | `python -m pytest -q backend/tests` from project root fails with `ModuleNotFoundError: No module named 'app'`; running `pytest -q tests` from `backend/` passes. | Add pytest configuration/package import paths or correct README command, then verify the exact documented command in CI. |
| P2 | **Progress stage can display out of order.** | [`backend/app/claude.py`](backend/app/claude.py) records stage 5 immediately after receiving a response, before extracting/validating it. A retry then records stage 4, so the UI can show completion before validation and regress. | Record the validation/complete stage only after a valid report is accepted; add a mocked retry/progress assertion. |
| P2 | **Unexpected live errors lose diagnostic detail.** | `run_live()` catches all exceptions; non-`ResearchError` failures return a generic user error and log only the exception class, not traceback/context. This makes provider/API regressions difficult to diagnose. | Log sanitized traceback and correlation/job ID; keep secrets and full sensitive request/response bodies out of logs. Preserve actionable user-facing errors. |
| P2 | **No health/readiness or runtime observability.** | Top-level API exposes no `/health`; Compose has no health check; no metrics/tracing/alerts. | Add liveness/readiness semantics, structured logs, metrics, provider/job counters, and alerts. |
| P3 | **Development checks are not uniformly reproducible.** | Frontend lockfile exists, but root had no `node_modules`; `frontend/check.mjs` is a manual visual script for an already-running server on port 8147 and writes screenshots/PDF outside the project. Python test dependency is a range rather than a lock. No CI configuration was found at the project root. | Separate manual visual helper from automated tests, document its side effects, pin/lock test tooling where practical, and create CI. |
| P3 | **HTTPX/Starlette test client deprecation warning.** | Backend tests pass but emit a warning that Starlette's `TestClient` integration with `httpx` is deprecated. | Track compatibility and update the test transport when upgrading the relevant Starlette/FastAPI/httpx versions. |

### Security posture: precise interpretation

The code includes useful local controls: loopback launcher and Compose binding, optional access token, trusted-host middleware, origin checks on writes, a custom request header, `Cache-Control: no-store` for API responses, response security headers, bounded Pydantic inputs, public website URL restrictions, and opt-out/handoff checks. The research client uses Anthropic web search rather than fetching arbitrary user-provided URLs from the backend.

These are **local application safeguards, not a production security boundary**. Do not expose the app directly to a network with the token unset. A shared static token is not a substitute for user identity, authorization, tenant separation, audit attribution, secrets management, transport security, abuse controls, or a security review.

## 7. Comparison of all 11 assessed repositories

Percentages below are transcribed from the supplied assessment and are not an independently measured benchmark. I inspected the current README or audit material for Agency-in-a-BOX, OpenGTM, AgentSDR, and Crynge; the remaining rows summarize the supplied assessment and should be revalidated against each repository's current code before implementation.

| Repository / score | Useful concept to reuse | What to avoid or verify |
|---|---|---|
| [z1fex/Agency-in-a-BOX - 87%](https://github.com/z1fex/Agency-in-a-BOX) | Onboarding interview, reusable company/ICP/voice profiles, campaign workflows, quality gates, content templates and persistent knowledge patterns. Translate proven prompts into versioned templates and deterministic pipeline steps. | Do not mistake prompt files for executable application agents or integrated channels. It requires Claude Code. Its README says 113+ agents but its structure description says 75 agent prompt files; verify inventory and quality claims. Avoid copying wholesale or coupling the web product to a local Obsidian vault. |
| [Crynge/marketing-orchestrator-llm - 79%](https://github.com/Crynge/marketing-orchestrator-llm) | Policy-as-code patterns, budget proposal review, counterfactual planning, channel KPI models, replayable decisions. | Do not auto-reallocate spend until real data, guardrails, approvals, and account integrations are proven. Its audit says some polyglot adapters were not compiled and notes moderate upstream Next.js advisories. Verify actual adapter completeness and deployment needs. |
| [buildingopen/opengtm - 77%](https://github.com/buildingopen/opengtm) | Lead discovery, ICP scoring, sourced company research, AEO checks, outreach sequence structure, and a generic Sheets webhook pattern. | Treat it as a CLI/GTM toolkit, not a complete marketing SaaS. Gemini is required for many research features; generic webhook sync is not an enterprise CRM integration. Review data-provider terms and contact accuracy. |
| [debpalash/OpenGTM - 76%](https://github.com/debpalash/OpenGTM) | Lead sourcing, enrichment waterfalls, buying signals, prospect research, and outbound sequence concepts. | Keep this as an optional lead-generation subsystem; do not make outbound automation the default behavior. Confirm provider contracts, provenance, privacy, and project test/deployment maturity before reuse. |
| [Kandid-ai/AgentSDR - 75%](https://github.com/Kandid-ai/AgentSDR) | Unified person/company record, enrichment tables, reply triage, channel status, DNC control, and provider setup concepts. | It is an SDR/CRM product with actual messaging integrations, not a campaign strategy/report generator. Its documented stack and providers add significant operational responsibility; comply with provider terms and applicable laws. |
| [xyluxx/openoutbound - 74%](https://github.com/xyluxx/openoutbound) | Sourced lead research, scoring, draft checks, human approval, and CRM sync concepts. | Reuse workflow ideas only after checking current code and tests. Do not infer robust compliance or production readiness from a feature list. |
| [eracle/OpenOutreach - 71%](https://github.com/eracle/OpenOutreach) | B2B ICP qualification, prospect research, and outreach workflow. | Narrower than the Studio's broader campaign planning. Verify actual sending controls and data provenance; avoid parallel CRM/outreach models. |
| [loopmark-opensource/loopmark-agent - 69%](https://github.com/loopmark-opensource/loopmark-agent) | Audience research, channel-specific content, and scheduling workflow ideas. | Do not add scheduling/publishing without a tested approval state machine and provider sandbox. Validate current framework maturity and channel permissions. |
| [robort-gabriel/Marketing-Analyst-AI-Agent - 67%](https://github.com/robort-gabriel/Marketing-Analyst-AI-Agent) | Market/competitor analysis and sourced report structure. | Analytical reports alone do not provide CRM, approvals, publishing, or closed-loop measurement. Verify source quality and repeatability before using outputs as facts. |
| [iamwaqargulzar/Marketing-Agent-OS - 65%](https://github.com/iamwaqargulzar/Marketing-Agent-OS) | Taxonomy and prompt/skill patterns for SEO, content, paid media, lifecycle, social, analytics, and RevOps. | A skill library is not a runtime, application, or integration. Select and test skills rather than copying a large unowned prompt corpus. |
| [yaojingang/GEOFlow - 63%](https://github.com/yaojingang/GEOFlow) | SEO/GEO content-quality checks and distribution workflow concepts. | Keep it a specialist SEO/GEO integration, not the top-level campaign orchestrator. Validate publishing rights, platform adapters, and quality checks. |

**Conclusion:** the current Campaign Studio is sufficient as the foundation for the PDF's planning-and-approval product. It is not sufficient as a production end-to-end marketing agent until CRM/lead data, authenticated approval, real delivery/publishing integrations, analytics, durable execution, and production operations are added.

## 8. Production-ready target pipeline

Do not implement this as 113 loosely coordinated agents. Build a small number of typed, observable services with explicit inputs/outputs and human approval boundaries.

1. **Workspace and brand context:** authenticated workspace, versioned brand profile, ICP/segments, approved claims, products, channels, locales, budget limits, and retention settings.
2. **Lead and data intake:** website/CRM/CSV/form sources; deduplicate organizations/people; record source URL, timestamp, confidence, permitted purpose, and consent status. Reject or quarantine records with unknown provenance.
3. **Research pipeline:** company/site/competitor/customer research with citations, source dates, evidence spans, confidence, and explicit unknowns. Keep untrusted web content as data, not instructions. Separate observed facts from hypotheses.
4. **Planning pipeline:** goals and baseline metrics -> audience/segment choices -> channel strategy -> campaign calendar -> budget proposals -> KPI definitions. Include constraints and assumptions in typed output.
5. **Content pipeline:** channel-specific briefs and drafts using approved brand voice/claims; platform-specific length/format checks; quality and policy checks; reviewer edits with versioned approval invalidation.
6. **Approval state machine:** separate states for plan, audience/list, content, spend, and execution. Record authenticated actor, decision, version, timestamp, scope, and reason. A change to an approved object invalidates dependent approvals.
7. **Execution adapters:** start with one CRM and one channel provider. All adapters need dry-run, sandbox tests, rate limits, idempotency keys, delivery status, retry handling, and explicit approval tokens. Email/WhatsApp require unsubscribe/STOP ingestion and suppression checks. Ads need account permissions and a distinct spend approval.
8. **Measurement and learning:** ingest provider delivery, spend, impression, click, conversion, and revenue events; normalize attribution and currency/time zones; compare actuals with defined baselines/targets; label estimates vs observed values. Do not call proposed KPIs ROI tracking.
9. **Operations and governance:** durable jobs, queue visibility, audit logs, metrics, backups, retention/deletion, consent exports, secrets rotation, incident handling, and least-privilege provider credentials.

### Recommended initial integrations

Choose integrations based on the first customer segment and obtain provider/legal approval before production use.

- **CRM/lead system:** start with CSV import/export plus one vendor adapter (for example HubSpot or Pipedrive), including mapping/deduplication and source/consent provenance.
- **Email:** one transactional/marketing provider with sandbox, verified sender/domain, bounce/unsubscribe webhooks, suppression, idempotency, and an approved send event.
- **WhatsApp:** Meta WhatsApp Business Platform or a vetted BSP; use templates/opt-in and status webhooks. Do not automate consumer WhatsApp Web.
- **Measurement:** GA4 and Google Ads/Search Console only after campaign IDs/UTMs and consent-aware analytics are defined.
- **Publishing:** add channel-by-channel. LinkedIn, Meta, Instagram, YouTube and Google have distinct API permissions and review requirements; represent unsupported channels as drafts, not as available integrations.

## 9. Prioritized implementation roadmap

Complexity estimates: **S** = a few days; **M** = roughly 1-3 developer-weeks; **L** = multi-sprint or external-provider dependent. Estimates assume one experienced full-stack engineer; integration/legal approval can extend them.

| Phase / priority | Developer tasks and affected modules | Suggested tools | Depends on | Acceptance criteria |
|---|---|---|---|---|
| **0. Canonical baseline - P0, S** | Initialize Git at the top-level root; decide disposition of nested Azure copy; document supported provider; correct test instructions; add a CI workflow. Check generated static assets are reproducible. | Git, GitHub Actions; pytest, npm scripts | None | Fresh clone can install from lockfiles, run the exact documented backend tests, build frontend, and run browser workflow. No secrets/data are tracked. |
| **1. Define product and data contracts - P0, S-M** | Define v1 scope, statuses, roles, channel meaning (draft vs enabled integration), report schema versions, consent evidence fields, KPI/event vocabulary. Add API contract docs. | Pydantic/OpenAPI, ADRs in project docs | Phase 0 | All user-visible capabilities are labeled accurately; API schemas distinguish proposed, approved, queued, sent, delivered, and measured states. |
| **2. Identity and authorization - P1, L** | Add OIDC login, users, workspaces, roles (operator/reviewer/admin), record-level authorization, secure session handling, and identity-backed audit events. Require authentication in non-local deployment. Update host/origin/TLS settings. | OIDC provider (Entra ID/Auth0/Keycloak), FastAPI dependencies, HTTPS reverse proxy | Phase 1 | Unauthenticated requests are rejected; one workspace cannot read or mutate another; only authorized reviewers can approve; tests cover cross-tenant access and approval attribution. |
| **3. Persistence and durable jobs - P1, L** | Introduce PostgreSQL and migrations; move campaign, report version, source, review, recipient, consent, opt-out, and job state into explicit records. Add durable queue/worker, retries, idempotency, cancellation, restart recovery, pagination. | PostgreSQL, SQLAlchemy 2 + Alembic; Celery or Dramatiq + Redis/RabbitMQ | Phases 0-1 | Migration and rollback tested; restarting API/worker does not lose jobs; duplicate job delivery does not duplicate execution; concurrent review writes return correct conflict; large campaign lists are paginated. |
| **4. Compliance and approval engine - P1, M-L** | Replace UI-only policy reminders with server-side policy decisions. Model consent purpose/channel/source/date/withdrawal; process unsubscribe/STOP events; add suppression checks at import, preview, queue, and immediately before execution. Version approvals and dependencies. | Typed policy service; tests; counsel-reviewed policy definitions | Phases 1-3 | No send/publish/spend can occur without current approval and valid audience/consent state; editing any dependent data invalidates approval; opt-out tests cover race and re-import cases. |
| **5. Research quality and provider boundary - P1, M** | Refactor Claude behind a provider interface; make model/tool configuration explicit; persist prompt/schema/provider version and citation metadata; improve error classification/logging; ensure progress only advances after successful validation. Add prompt-injection, missing-citation, invalid-schema, timeout, and quota tests. | Anthropic SDK or maintained HTTP client; Pydantic; OpenTelemetry/Sentry | Phases 1-3 | Sandbox live run succeeds; invalid/empty responses fail visibly; facts/hypotheses are distinguished; citations resolve to sources; secrets are never logged; retry/progress sequence is monotonic. |
| **6. CRM and lead intake - P2, L** | Add CSV import/export, lead list, contact/company dedupe, provenance and confidence, lifecycle/status/owner/follow-up, and one CRM sync. Keep opt-outs and permitted purpose in the canonical record. | Pandas only if needed; CRM official SDK/API; webhook signing | Phases 2-4 | Import preview and validation work; duplicate handling is deterministic; source/consent fields survive round trip; revoked/opted-out records cannot enter an execution audience. |
| **7. First outbound connector - P2, L** | Implement one provider (recommend email first for an MVP) with sandbox, sender verification, audience preview, approved content version, send idempotency, unsubscribe/bounce webhooks, delivery status, rate limits, and provider-error recovery. Add WhatsApp only after separate policy/provider approval. | Official provider SDK/API, webhook signature verification, sandbox | Phases 2-4, 6 | Tests prove the provider is not called before approvals; retries do not duplicate sends; unsubscribe is recorded and suppresses future sends; delivery state is visible and auditable. |
| **8. Measurement/ROI - P2, L** | Define event schema and attribution; ingest actual spend, delivery, clicks, leads, conversions, and revenue from one analytics/ad source. Compare observed results with baseline/target and clearly mark incomplete attribution. | GA4/Google Ads APIs, warehouse or PostgreSQL event tables, scheduled ingestion | Phases 2-3, 7 | Dashboard values trace to provider events; currency/time-zone and attribution rules are explicit; estimates are never labeled observed ROI; ingestion is idempotent and reports gaps. |
| **9. Additional channel publishing - P3, L per channel** | Add one provider adapter and approval-specific state for each supported channel. Treat SEO content as content delivery unless a publishing CMS connector exists. Implement Google/Meta/LinkedIn/Instagram/YouTube only with supported permissions. | Official platform APIs; sandbox/test pages; webhook/event adapters | Phases 2-8 | Each channel has connector health, token scope, dry-run, publish status, rollback/removal strategy, and provider contract tests. Unsupported channels remain clearly draft-only. |
| **10. Production operations - P1/P2, M-L** | Add health/readiness, metrics/traces, structured logs, alerting, secret rotation, backup/restore, retention/deletion, rate limiting, deployment manifests, and incident/runbook docs. Add dependency and container scanning. | OpenTelemetry, Prometheus/Grafana or hosted equivalent, Sentry, secret manager, GitHub Actions | Phases 2-3; parallel work possible | CI covers backend, frontend, integration mocks, and security-sensitive authorization; backup restore is rehearsed; deployment blocks on failed migrations/health checks; secrets never appear in logs/artifacts. |

### Recommended delivery increments

- **MVP hardening:** Phases 0-5. Ship a reliable, authenticated, research/planning/review product that still requires manual delivery.
- **Controlled execution:** Phases 6-7 for one CRM and one outbound channel. Keep send paths behind feature flags and sandbox until compliance and approval criteria pass.
- **Closed-loop agent:** Phase 8, then carefully selected Phase 9 channel adapters. Only after ingestion exists should the product claim performance measurement or ROI.
- **Production operations:** Complete Phase 10 before accepting real customer data or operating public endpoints; parts of it must begin alongside identity and persistence, not be deferred to the end.

## 10. Required configuration and deployment decisions

### Current local setup

- Python 3.11+; Docker currently builds on Python 3.13.
- Node.js 20.19+ and `npm ci` in `frontend/` for frontend development/build.
- Copy `backend/.env.example` to `backend/.env` and set `ANTHROPIC_API_KEY` to enable Claude research. `CLAUDE_MODEL` defaults to `claude-sonnet-4-6`; use a model available to the account and confirm web-search permission/quota.
- Set a long random `STUDIO_TOKEN` for a shared local machine. This is a single shared code, not a suitable multi-user production login.
- Set `ADOPLE_DB` only when a custom database path is needed. Docker sets `/data/adople.sqlite3` and persists the volume.
- Use the Windows launcher for loopback local operation. Do not expose Uvicorn/Docker publicly with the token unset.

### Decisions needed before production

1. Claude-only vs provider-neutral model abstraction; provider credentials and allowed models.
2. Single-tenant private install vs multi-tenant SaaS; identity provider and organization model.
3. Initial CRM, email provider, WhatsApp provider, and analytics source.
4. Target countries, legal review, consent records, retention period, data residency, and deletion/export obligations.
5. Hosting platform, TLS/reverse proxy, trusted host allow-list, secret manager, PostgreSQL, durable queue, backups, monitoring, and incident owner.
6. Which channel operations are draft-only, which may be automated, and the exact human approval roles and spend limits.

## 11. Final retain / modify / remove / integrate / build recommendations

### Retain

- The brief-to-report user flow and four-week plan structure from the proof of concept.
- Pydantic structured outputs, source references, confidence labels, and distinction between hypotheses and evidence.
- Draft editing with approval invalidation, version checks, exact-preview handoff digest, and explicit "nothing has been sent" UX.
- Local-first sample and deterministic mode, responsive UI, print/JSON export, and focused end-to-end tests.
- Loopback defaults and the non-root Docker user.

### Modify

- Fix the README test command and project-root Git setup.
- Make AI-provider progress monotonic and improve sanitized diagnostic logging.
- Add health/readiness, pagination, data lifecycle, migrations, durable job processing, and environment-specific host/security configuration.
- Replace free-text reviewer identity and optional shared-token assumptions for remote deployments.
- Turn policy labels into versioned server-side decisions and distinguish operator assertions from verified consent.
- Label all unsupported channel capabilities as draft-only, and distinguish proposed KPI targets from actual tracking.

### Integrate selectively

- Use Agency-in-a-BOX workflow/template concepts as reviewed, version-controlled prompt assets.
- Prototype lead discovery/ICP/AEO concepts from OpenGTM and sourced research concepts from analyst/SEO repositories.
- Study AgentSDR's unified lead record and provider setup for an eventual CRM/outbound module.
- Study Crynge's policy-as-code and budget simulation patterns only after actual metrics and provider data exist.

### Avoid

- Replacing the existing web application with a prompt-only repository when the desired product is a web app.
- Adopting "113 agents" as an architecture requirement; agent count does not equal correctness, safety, or production quality.
- Claiming execution, CRM integration, compliance, or ROI tracking before the corresponding code and tests exist.
- Automatically sending messages or reallocating spend before authenticated approvals, provider constraints, consent/opt-out controls, audit trails, and sandbox tests are complete.

### Build from scratch

- Identity and tenant authorization, a durable workflow/approval state machine, normalized campaign/lead/consent/measurement data, CRM ingestion, provider adapters, actual KPI attribution, and production operational controls. These capabilities are not present in the top-level code and should be implemented as explicit services/contracts rather than assumed to be supplied by the existing AI prompt.

## 12. Verification record and evidence limitations

Validation performed against the top-level project:

- Backend: `pytest -q tests` from `backend/` -> **10 passed**, with one Starlette/httpx deprecation warning.
- Frontend: `npm run build` in `frontend/` -> TypeScript check and Vite production build passed.
- Browser flow: `npm run test:e2e` -> passed mobile layout, sample/local run, editing/approval reset, reviewer approval, recipient verification fields, preview/manual handoff, opt-out, persistence, and JSON export.
- `npm ci` reported 0 vulnerabilities at that time.
- Actual Claude API, Docker Compose, external provider integrations, production authentication, backups, and production traffic were not tested.
- The root test command as printed in the README failed from the project root because the tests import `app`; it passes when run from `backend/`.
- The root `backend/.env` did not exist and no Anthropic key was present in the process environment at inspection time.
- A second nested copy exists and is not equivalent to the assessed top-level project.
- The ChatGPT shared conversation link only exposed a share landing page to retrieval; no claims in this report rely on its inaccessible contents.

The main evidence files are [`README.md`](README.md), [`backend/tests/test_studio.py`](backend/tests/test_studio.py), [`frontend/tests/flow.mjs`](frontend/tests/flow.mjs), [`frontend/package.json`](frontend/package.json), [`backend/.env.example`](backend/.env.example), [`Dockerfile`](Dockerfile), and [`compose.yaml`](compose.yaml). Repository feature/score claims beyond the inspected READMEs should be rechecked against pinned commits before code is copied or an integration decision is made.
