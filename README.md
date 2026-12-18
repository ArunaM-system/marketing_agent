# Adople AI Campaign Studio

A complete React and TypeScript frontend with a Python FastAPI backend. Built from the supplied campaign-agent brief, including the fictional Kovai Flowtech Pumps example.

## Run on Windows

Requires Python 3.11 or later. Extract the ZIP and double-click `Start-Windows.cmd`, or run `python start.py`. The launcher installs pinned Python packages in a project virtual environment on first use, starts FastAPI on `127.0.0.1:8000` and opens the browser. Use `python start.py --port 8080` for a different port. Install Python 3.11 or later if the `python` command is missing.

## Optional Claude web research

Sample and brief-only planning work without an API key. To enable research, copy `backend/.env.example` to `backend/.env`, add an Anthropic API key and restart. API usage is billed by Anthropic. Live research requires a real public website and internet access. The app stores cited results in each report, and failed research is clearly marked.

## React development

Requires Node.js 20.19 or later. In `frontend/`, run `npm ci` and `npm run dev`. Vite serves port 5173 and proxies API calls to FastAPI on port 8000. Run FastAPI separately from `backend/` with `python -m uvicorn app.main:app --reload --host 127.0.0.1`. To rebuild the compiled website embedded in the backend, run `npm run build` in `frontend/`. The ZIP already includes the compiled website, so Python alone can run the delivered app.

## Included

Company research, ranked growth issues, citations and confidence labels, a four-week plan, proposed KPIs and budget, keyword ideas, editable drafts, persistent reviews, SQLite history, PDF printing, JSON export, reusable company briefs, an opt-out registry and recipient-specific messaging previews. Campaign channels include LinkedIn, Google Search, SEO, WhatsApp, Email, Instagram and YouTube.

Live mode calls Anthropic's Messages API with web search. Review all sources and claims. The sample uses fictional company information, names, metrics, product details and budget.

## Message handoffs

The app does not send, publish, schedule or buy. It creates one handoff preview for a manually selected, verified recipient. Email and WhatsApp previews require a consent record, approval of the plan and draft, sender details, a postal address and a fresh opt-out check. Users must verify destination, consent, claims, policy and local rules before manually delivering any message. Opt-out footers are added to previews, and unresolved placeholders block handoff.

## Protect the workspace

The service binds to loopback by default. On a shared computer, configure `STUDIO_TOKEN` in `backend/.env` before launching. Keep this private app on a trusted network. The optional Docker Compose configuration also binds to loopback and stores SQLite data in a persistent volume.

## Checks

Run backend tests from the root with `python -m pytest -q backend/tests`. Run the Playwright browser workflow from `frontend/` with `npm run test:e2e` after installing dependencies. The checks cover API validation, campaign persistence, approvals, edit resets, opt-outs, mocked Claude citations, mobile layout and recipient-specific handoff.
