# Progress — Brasaland Digital

Verified **2026-09-16** on clone `Rickycastro1940/ai-engineering-company-project-monorepo`, branch `feature/auth-frontend`. Gaps below are scored against root [`CONTEXT.md`](../CONTEXT.md) department needs.

## Agent infrastructure (aligned to `CONTEXT.md`)

- Root `CONTEXT.md` / `CONTEXT.es.md` replaced with official Brasaland briefings (`00-general-contexts/CONTEXT-brasaland-briefing.*.md`). Placeholder four-company list removed.
- `memory-bank/` (`Projectbrief.md`, `Techcontext.md`, this file) cites `CONTEXT.md` departments, currencies, and Technology/Executive needs.
- `AGENTS.md` + `.agents/rules/00-operating-loop.md` (**always active**) enforce Brasaland-only facts from `CONTEXT.md`.
- Skill `.agents/skills/verify-brasaland-api/` checks the running API against Technology’s central-API list in `CONTEXT.md` (locations, menus, sales, customers, suppliers) plus the inventory slice used for Operations stock.

## Coverage vs `CONTEXT.md` (this checkout)

| `CONTEXT.md` need | Status in monorepo |
| --- | --- |
| Technology: central API (locations, menus, sales, customers, suppliers) | **Present (seeded)** — `locations`/`menus`/`sales`/`customers`/`suppliers`/`inventory=present` plus `knowledge=present` (`POST /knowledge/query`) and `realtime=present` (`GET /realtime/ops-alerts/stream` and guest `GET /realtime/concierge/stream`, `WS /concierge/ws`) on `uvicorn api.app:app` (`:8000`). Knowledge retrieval on `brasaland_kb` is hybrid (dense + BM25 sparse) with a cross-encoder re-rank (`COHERE_API_KEY`, local fallback). Not a live POS or invoice feed |
| Technology: telemetry + pipeline to dashboards | **Partial** — live no-sales SSE on `GET /realtime/ops-alerts/stream` plus Part 2 weekly location cost/waste ETL, Prefect stage subflows, KPI unit tests, CLI, and backoffice Monday weekly report; `POST /telemetry/events` bulk-inserts into Supabase `public.telemetry_events`, and `GET /telemetry/report` serves a cached engineering report (`events_per_day`, `error_rate_by_type`, `latency_by_day`, `auth_failure_rate`) that the backoffice `/telemetry` page charts. The Monday extractor still selects `event_payload`, which this collector table does not have. Nightly landing copy is `scripts/nightly_export.py` (OS cron `0 2 * * *` America/Bogota, status in `public.job_runs`), not a FastAPI scheduler. `data/pipelines/public_site_snapshot.py` reads the public site into JSON Lines and SQLite (guest menu and the locations printed on the page). Groq inventory-agent calls record latency and token usage, with a `/feedback` score hook: Langfuse when `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are set, in-process no-op otherwise (`agents/llmops/`). A Llama Guard-style rail keeps that assistant on restaurant operations and blocks proprietary supplier data. Location POS telemetry is still not live |
| Operations: sales per location COP/USD; no-sales alerts; smart ordering | **Partial** — seeded `GET /sales` tickets and `/sales/overview` (COP and USD, 14 locations) plus `/sales/alerts`; `POST /sales` stores a ticket and calls `record_sale` so the live no-sales alert on backoffice `/accessible` sees that location; Next.js `uis/portal` `/ops/sales` shows per-location sales in COP and USD. Centralized incident manager is on `/api/incidents` and backoffice `/incidents` (Felipe: branch, category, status). `POST /suppliers/applications/review` lets Restaurant Operations write the approval summary on a LangGraph handoff before a new supplier feeds the kitchens. Guest concierge drafts an order for one of the 14 kitchens in that location's currency and shows the other list price (`WS /concierge/ws`, `GET /realtime/concierge/stream`); placed orders are `GET /concierge/orders` and are not POS tickets. Monthly chain forecast for purchasing sits in `data/eval/sales_forecast/` (2024–2025 holdout). Smart ingredient ordering from stock is still open. Next-day peak hour and protein/produce kilograms are on `GET /forecasts/demand` (mocked history, local holidays, temperature and rain). Not a live stock or POS feed |
| Procurement: supplier price history, consolidated spend | **Partial** — seeded `GET /suppliers` (20 suppliers, Colombia and Florida, price history and alerts); `POST /suppliers/applications/review` runs a LangGraph graph (Supplier → Compliance (knowledge base) → Operations) and returns an approval summary for Lucía Fernández (COP or USD by market). Monday weekly purchase cost / price-alert frequency still separate; `GET /forecasts/demand` rolls protein and produce kilograms into an illustrative purchase total kept separate in COP (Colombia) and USD (Florida). Invoices are not live |
| Marketing: digital Brasa Points, CRM, personalisation | **Partial** — `GET /customers` CRM seed with `brasa_points_balance` on physical stamp cards; Next.js `uis/portal` `/points`; public production site is `uis/website-classic/` (dish photos, menu, locations, Brasa Points, allergens, supplier application, EN/ES), restored from commit `2465196`. The guest card and `GET /menus/catalogue` now share grill, sides, and sauces (14 plates) with COP and USD list prices in every kitchen. Every plate on `uis/website-classic/menu.html` has a photo. The Vite app in `uis/website/` is not what Vercel publishes. `CONTEXT.md` still describes stamp cards as today’s in-restaurant programme. Guests can ask that menu (COP and USD), allergens, and place an order at `GET /concierge/`; a voice clip uses `BRASALAND_AUDIO_MODEL` when `BRASALAND_AUDIO_API_KEY` is set, and typed text when it is not |
| People: HR portal / KPIs by country | **Not done** |
| Training: recipe catalogue, push to 14 locations | **Partial** — `POST /knowledge/query` searches the four English standards (allergens, waste, ordering, Brasa Points) and returns cited chunks. Location managers reach that answer on `WS /knowledge/ws` as `manager_support` (`token_chunk`, stop with `interrupt`, end with `generation_interrupted` or `generation_completed`). Not a full recipe catalogue and not a push to all 14 kitchens |
| Executive: sales USD+COP dashboard, NL assistant, Monday 07:00 report | **Partial** — seeded `GET /sales/overview` and portal `/ops/sales` chain totals in COP and USD; Monday weekly ops & finance report in the backoffice; n8n export `workflows/brasaland-monday-leadership-report.n8n.json` schedules Monday 07:00 America/Bogota, logs into the central API, pulls `GET /reporting/weekly-location-performance`, and delivers COP/USD leadership copy (email, Slack, CSV) with a failure branch. Standards questions can go to `POST /knowledge/query` or the streamed chat at `GET /knowledge/ui`. A random-forest holdout on consolidated monthly revenue (USD, illustrative COP) is in `data/eval/sales_forecast/`. A chain sales dashboard remains open |

## Latest manager support chat (2026-10-27)

Department served: **Operations** (Felipe Guerrero — location managers) and **Training** (Jake Morrison — cited standards). Technology hosts `WS /knowledge/ws`.

`POST /knowledge/query` still returns one answer. The socket streams `token_chunk` for agent `manager_support`. A question sent during a reply sends `interrupt` with `new_input`: the partial bubble stays marked interrupted and the next answer is a new bubble. Any number of sockets can subscribe to one `BRS-CHAT-` thread. The page reconnects after 1s, 2s, 4s, up to 30s, and restores `support_session.messages` before it appends tokens. Reload keeps the same id in `sessionStorage`.

```text
NO_SALES_MONITOR=0 python3 -m pytest tests/test_websocket_chat.py tests/test_knowledge_query.py -q
# 22 passed
node --test tests/test_chat_reconnect_delay.mjs
# reconnect delay 1s, 2s, 4s, cap 30s
```

## What already runs (engineering)

| Area | Evidence |
| --- | --- |
| Inventory API + Groq agent | `services/api/inventory.py` (CSV-backed flat imports; no package-relative `.auth`), `agent.py` |
| Incident analysis UI | `uis/web` |
| Weekly cost/waste pipeline + Celery | `data/process/location_kpis.py`, `data/pipelines/pipeline.py`, `services/reporting/main.py`, `services/tasks.py`; Compose Redis/Flower/worker |
| Public corporate website | `uis/website/` — Vite/React, route `/`, brand tokens + components from `CONTEXT.md`; screenshot `docs/screenshots/website-corporate-home.png` |
| Internal backoffice | `uis/backoffice/` — JWT session; `/accessible` locations+inventory; `/reporting/weekly-performance` Monday weekly ops & finance report (COP/USD) |
| Locations API | `services/api/locations.py` — 14 locations, Colombia 8 / Florida 6, COP+USD; **Bearer JWT required** |

## Latest auth-frontend evidence (`feature/auth-frontend`)

Department served: **Technology** (JSON auth API restored onto the central FastAPI app) + **Operations/Executive** (staff backoffice is now session-gated).

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
GET /locations/overview without token → 401
POST /auth/login → 200 + user + access_token
GET /locations/overview with Bearer → 200, 14 locations, COP+USD
GET /inventory with Bearer → 200
pytest tests/test_users_api.py → 17 passed
cd uis/backoffice && npm run build → green
GET /auth/me with Bearer → email + name/phone/address
PUT /profiles/me anonymous → 401; with Bearer → 200 contact fields
Browser /account/profile → GET /auth/me email + contact; save → PUT /profiles/me 200 “Profile updated.”
/account/change-password still renders after profile save
Client guard: no token → /login?next= for /, /accessible, /account/profile, /account/change-password
Login stores auth_token in localStorage; /accessible loads locations+inventory with Bearer
Logout removes auth_token and lands on /login
Protected 401 → clearSessionAndRedirectToLogin()
uis/website `/` (5173) loads corporate home with no login redirect
GET /auth/me with invalid Bearer → 401
E2E eval: register → token stored → /accessible; /account/profile email+name; PUT /profiles/me 200; logout /login no token; invalid JWT → GET /auth/me 401 → /login no token
Website `/` no auth_token, no login links
React 19.3.0 + react-dom in uis/backoffice and uis/website; vite-plugin-react; npm run build bundles createRoot/useState
Live #root has __reactContainer$ on :5174/login and :5173/

```

JWT login/register for the staff console is **present**. Technology’s menus/sales/customers/suppliers nouns remain **missing**.

## Latest verify-brasaland-api evidence (`feature/agent-memory-bank`)

Department served: **Technology** (central API coverage) + **Marketing** (corporate site) + **Operations/Executive** (backoffice location footprint).

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
GET http://127.0.0.1:8001/docs → 200
locations=present
menus=missing
sales=missing
customers=missing
suppliers=missing
inventory=present
path_count=14
GET /locations/overview → 14 locations (company Brasaland)
GET /inventory → 200
```

Skill **passed** (criteria 1–4 + 6). Technology central API is **not complete** while menus/sales/customers/suppliers remain `missing`.

## Latest error-handling audit (`feature/error-handling-audit`)

Department served: **Technology** (central API must fail safely) + **Operations/Executive** (staff see errors, not a blank console).

```text
pytest tests/test_error_handling.py tests/test_users_api.py -q → 19 passed
cd uis/backoffice && npm run build → green
cd uis/website && npm run build → green
Checklist: docs/error-handling-audit.md
```

## Latest three-state fetch UI (`feature/error-handling-audit`)

Department served: **Operations/Executive** (staff console must not go blank while locations/inventory load) + **Technology** (session and API failures need a retry path).

```text
cd uis/backoffice && npm run build → tsc -b && vite build green
Browser :5174/login invalid credentials → alert + Sign in retry CTA; button showed Signing in…
Register Creating account… then /accessible with 14 locations (COP+USD roster)
/account/profile → email async-ui-0918@brasaland.test + Save profile form
uis/website has no fetch (static corporate home)
```

## Latest user-facing error copy (`feature/error-handling-audit`)

Department served: **Operations/Executive** (staff see plain-language failures with retry/home/support) + **Technology** (API errors are mapped, not dumped).

```text
cd uis/backoffice && npm run build → tsc -b && vite build green
```

## Latest FastAPI exception scope (`feature/error-handling-audit`)

Department served: **Technology** (central API handlers catch I/O at the call site; programming errors still hit the generic 500 handler).

```text
uv run python -m pytest tests/test_error_handling.py tests/test_users_api.py -q → 24 passed
```

## Latest structured HTTP errors (`feature/error-handling-audit`)

Department served: **Technology** (central API returns 400/404/422/500 as JSON, never Python tracebacks).

```text
uv run python -m pytest tests/test_error_handling.py tests/test_users_api.py -q → 24 passed
Envelope: status, code, message, detail (422 detail remains field loc/msg/type)
GET /inventory RuntimeError → 500 {"code":"internal_error","message":"Internal server error"} no traceback
```

## Latest secret-safe errors + external calls (`feature/error-handling-audit`)

Department served: **Technology** (client JSON must not leak connection strings, keys, or host paths; LLM/Qdrant/Supabase calls must fail closed).

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
GET http://127.0.0.1:8000/docs → 200
locations=present
menus=missing
sales=missing
customers=missing
suppliers=missing
inventory=present
path_count=21
uv run python -m pytest tests/test_error_handling.py tests/test_users_api.py -q → 27 passed
error_body(500, postgres://… / sk- / /Users/) → generic Internal server error
ExternalServiceError("language model") on GET /inventory → 503 language model is unavailable
```

Skill **passed** (criteria 1–4 + 6). Technology central API remains **incomplete** while menus/sales/customers/suppliers are `missing`.

## Latest script file/CSV error handling (`feature/error-handling-audit`)

Department served: **Technology** (CLI tools must fail closed) + **Operations** (incident CSV analysis for kitchens/locations).

```text
uv run python -m pytest tests/test_scripts_io.py tests/test_error_handling.py -q → 16 passed
uv run python scripts/analyze.py scripts/does-not-exist.csv → STDERR + exit 1
```

## Latest log redaction (`feature/error-handling-audit`)

Department served: **Technology** (no stack traces or host paths in operator consoles) + **Marketing** (public site ErrorBoundary).

```text
uv run python -m pytest tests/test_error_handling.py tests/test_scripts_io.py -q → 16 passed
cd uis/backoffice && npm run build → green
cd uis/website && npm run build → green
ErrorBoundary console.error no longer includes error or componentStack
```

## Latest finally / client-safe / script I/O closeout (`feature/error-handling-audit`)

Department served: **Technology** (structured HTTP, no env names in 503s) + **Operations/Executive** (loading flags always clear; login session failure has retry).

```text
uv run python -m pytest tests/test_error_handling.py tests/test_scripts_io.py tests/test_users_api.py -q → 33 passed
cd uis/backoffice && npm run build → green
```

## Latest business performance pipeline Part 2 (`cursor/business-performance-pipeline-part2-4f14`)

Department served: **Technology** (Nicolás — pipeline into ops/finance dashboards) + **Restaurant Operations** (Felipe — purchase/waste/stockouts) + **Procurement** (Lucía — purchase cost + price alerts) + **Executive** (Mariana — Monday location-week numbers).

Implemented against `CONTEXT-company.md` (KPIs to Measure / destination schema / endpoints) and approved `data/pipelines/PIPELINE_DESIGN.md`:

- Pure transform in `data/process/location_kpis.py` (dedupe on `telemetry_events.id`, five KPIs, roster `location_id`s).
- Prefect **3** flow `brasaland_weekly_performance_pipeline` with stage subflows
  `extract_brasaland_data_flow` → `transform_brasaland_kpis_flow` → `load_brasaland_reporting_flow`
  and tasks `extract_telemetry_events` / `extract_domain_data` / `aggregate_location_kpis` /
  `upsert_to_reporting_table` into `reporting.weekly_location_performance`.
- Extract lands in `data/raw/`; validation output in `data/eval/last_validation.json`.
- Destination `reporting.weekly_location_performance` + run log `reporting.pipeline_runs` (SQL in `data/pipelines/reporting_schema.sql`); mirror `data/pipelines/last_run.json`.
- HTTP shell in `services/reporting/` only — engineering telemetry left alone.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
uv run python -c "import prefect; print(prefect.__version__)" → 3.4.25
uv run python -m pytest tests/pipelines/ -q → 23 passed
Idempotent load: upsert on_conflict=location_id,week_start (CONTEXT PK); identical re-run payloads
Run metadata: started_at, finished_at, records_processed, status, error_message → pipeline_runs + last_run.json + pipeline_run_log.jsonl
```

## Latest Phase one — Prefect subflows (`cursor/pipeline-phase1-subflows-4f14`)

Department served: **Technology** (Nicolás — pipeline structure) + **Operations/Executive** (weekly KPI stages stay readable and isolatable).

Hardened `data/pipelines/pipeline.py` so Monday ETL is three stage `@flow` subflows with explicit I/O (no shared globals), plus optional eval as its own subflow:

| Subflow `name=` | Inputs → Outputs |
| --- | --- |
| `extract_brasaland_data_flow` | `(start_date, end_date)` → `(telemetry_df, locations_df)` |
| `transform_brasaland_kpis_flow` | `(telemetry_df, locations_df, week_start)` → `kpis_df` |
| `load_brasaland_reporting_flow` | `kpis_df` → rows upserted |
| `eval_brasaland_snapshot_flow` | `(kpis_df, week_start)` → validation dict (`return_state=True` from main) |

Main flow remains `brasaland_weekly_performance_pipeline`. Destination stays `reporting.weekly_location_performance`. `PIPELINE_DESIGN.md` Phase 4 name contract updated.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
.venv/bin/python -m pytest tests/pipelines/test_prefect_stages.py tests/pipelines/test_name_contract.py -q → 14 passed
.venv/bin/python -m pytest tests/pipelines/ -q → 30 passed
```

## Latest Phase two — transform unit tests (`cursor/pipeline-phase2-transform-tests-4f14`)

Department served: **Technology** (Nicolás — KPI transform correctness) + **Restaurant Operations** (Felipe — purchase/waste/stockouts) + **Procurement** (Lucía — purchase cost + price alerts).

Extended `tests/pipelines/test_pipeline.py` with isolated in-memory unit tests for CONTEXT-company.md "KPIs to Measure" (no DB / external APIs): `total_purchase_cost`, `total_waste_cost`, `waste_ratio` (hand-calculated 4dp + zero-purchase → 0), `stockout_events_count` / `price_alert_events_count`, Prefect task `.fn` parity, and defensive malformed payloads (non-dict, null cost/location, wrong cost type, missing columns).

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
.venv/bin/python -m pytest tests/pipelines/test_pipeline.py -v → 14 passed
```

## Latest Phase three — CLI after subflow refactor (`cursor/pipeline-phase3-cli-4f14`)

Department served: **Technology** (Nicolás — Monday-runnable pipeline into ops/finance) + **Executive** (Mariana — Monday 07:00 America/Bogota reporting cycle).

After Phase one subflow hardening, restored Part 2 / Phase 4 script entry onto the same Prefect flow (did not invent a new CLI module):

- `if __name__ == "__main__"` → `main()` → `brasaland_weekly_performance_pipeline` / `run_pipeline`
- Flags: `--start-date`, `--end-date`, `--offline` (also auto-offline when `SUPABASE_*` unset)
- Offline rebinds `fetch_telemetry_events` / `fetch_domain_locations` / `persist_kpi_records` so extract → transform → load subflows still run with explicit I/O
- `PIPELINE_DESIGN.md` Script-based execution / Intended reporting schedule docs kept (same commands)

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
.venv/bin/python data/pipelines/pipeline.py --offline --start-date 2026-09-21 --end-date 2026-09-28
→ exit 0; status=Success records_processed=9
  subflows: extract_brasaland_data_flow → transform_brasaland_kpis_flow → load_brasaland_reporting_flow (Completed)
.venv/bin/python data/pipelines/pipeline.py --offline
→ exit 0; status=Success records_processed=9; window=[2026-09-14, 2026-09-21)
.venv/bin/python -m pytest tests/pipelines/ -q → 36 passed
```

## Planned next steps (order)

1. Keep every product change traceable to a `CONTEXT.md` department need (name the section in the PR/commit).
2. Central API nouns **locations, menus, sales, customers, and suppliers** are seeded on `uvicorn api.app:app`. A live POS, live invoices, and a digital Brasa Points wallet are still open.
3. Executive path: chain sales in **USD and COP** are seeded and shown on portal `/ops/sales`. Monday 07:00 delivery is the n8n workflow in `workflows/` (it reads the reporting API; it does not enqueue the pipeline). Keep Mariana’s NL assistant on the documented agent loop.
4. Later phases: keep staff dashboard consumers for `reporting.weekly_location_performance` current; extend sales USD+COP for Mariana.
5. Do not rewrite the monorepo or invent another company.

## Latest Phase four — business dashboard (`cursor/pipeline-phase4-dashboard-4f14`)

Department served: **Executive** (Mariana — Monday location-week numbers) + **Restaurant Operations** (Felipe — purchase/waste/stockouts) + **Procurement** (Lucía — purchase cost + price alerts) + **Technology** (Nicolás — reporting feed on central API).

Backoffice page `/reporting/weekly-performance` fetches Bearer-gated `GET /reporting/weekly-location-performance` and renders every CONTEXT-company.md KPI (Purchase cost, Waste cost, Waste ratio, Stockout frequency, Price alert frequency) with chain-week period (`week_start` + `[Monday, next Monday)` America/Bogota) and COP/USD rows. Vite proxies API paths only (`/reporting/weekly-location-performance`, `/reporting/pipeline-runs`) so the SPA route is not swallowed. Reporting routes mounted on `services/api/app.py` with JWT; offline KPI store readable when Supabase unset.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
GET http://127.0.0.1:8000/docs → 200
locations=present menus=missing sales=missing customers=missing suppliers=missing inventory=present reporting=present
path_count=25
GET /reporting/weekly-location-performance without token → 401
GET /reporting/weekly-location-performance with Bearer → 200, week_start=2026-09-21, COP+USD rows, five KPI columns
cd uis/backoffice && npm run build → tsc -b && vite build green
.venv/bin/python -m pytest tests/pipelines/ -q → 41 passed
```

Skill **passed** (criteria 1–4 + 6). Technology central API remains **incomplete** while menus/sales/customers/suppliers are `missing`.

## Latest Phase four stakeholder UX (`cursor/pipeline-phase4-stakeholder-ux-4f14`)

Department served: **Executive** (Mariana) + **Restaurant Operations** (Felipe) + **Procurement** (Lucía) — Monday report must be legible without API/table jargon.

Hardened `uis/backoffice` Monday weekly report copy for leadership:

- Title/nav: “Monday weekly ops & finance report” / “Monday weekly report” (not “Weekly KPIs” / KPI query)
- Lead and empty states drop endpoint paths, table names, Bearer, backticks, CLI commands, and engineering telemetry notes
- Column labels stay CONTEXT-company.md exact: Purchase cost, Waste cost, Waste ratio, Stockout frequency, Price alert frequency
- Period shown as chain week starting Monday YYYY-MM-DD (America/Bogota); location column shows friendly names only (no raw `location_id` as primary label)
- Still fetches `GET /reporting/weekly-location-performance` under the hood

Prefect / test vocabulary: `PIPELINE_DESIGN.md` Phase 4 `name=` contract already matches `data/pipelines/pipeline.py` and `tests/pipelines/test_name_contract.py` (`brasaland_weekly_performance_pipeline`, `extract_brasaland_data_flow`, `transform_brasaland_kpis_flow`, `load_brasaland_reporting_flow`, `eval_brasaland_snapshot_flow`, domain tasks). No renames required; no generic `extract_data` / `business_metrics` left.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
.venv/bin/python -m pytest tests/pipelines/ -q → 41 passed
cd uis/backoffice && npm run build → tsc -b && vite build green
Manual UI (CDP): login → Monday weekly report; audit forbidden jargon hits=[]; required KPI labels present; friendly location names; COP+USD; period America/Bogota
Artifacts: stakeholder_ux_03_monday_report.png, stakeholder_ux_04_kpi_table.png, stakeholder_ux_monday_report_walkthrough.mp4
```

## Latest milestone 9 — n8n Monday leadership report (`cursor/n8n-monday-leadership-report-3cb7`)

Department served: **Executive** (Mariana Restrepo — automated weekly report Monday 07:00) with **Restaurant Operations** (Felipe Guerrero) and **Procurement** (Lucía Fernández) figures on the same report (purchase, waste, stockouts, price alerts, COP and USD kept separate).

Importable workflow `workflows/brasaland-monday-leadership-report.n8n.json` (inactive until credentials exist):

- Schedule cron `0 7 * * 1` with workflow timezone `America/Bogota` (not America/New_York: Bogotá has no daylight saving, and the chain week in `previous_chain_week_bounds` is America/Bogota). Manual trigger for a grader test.
- `POST /auth/login` using `BRASALAND_STAFF_EMAIL` / `BRASALAND_STAFF_PASSWORD`, then `GET /reporting/weekly-location-performance?week_start=` with Bearer JWT.
- Leadership text plus CSV under `/home/node/brasaland-reports` (host `workflows/out/`). Email (SMTP credential placeholder, CSV attached) and Slack (API credential placeholder) run when their env vars are set.
- Error output from login, missing token, KPI query, format, CSV write, email, and Slack writes `brasaland-weekly-failure.txt` and notifies when delivery env vars are set.
- Local n8n: `workflows/docker-compose.n8n.yml` (`n8nio/n8n:1.123.81`). Root `docker-compose.yml` was not changed.
- No live secrets in the export. Docker was not available in this run, so n8n itself was not started; the export was checked with the structure script and Node execution of the embedded week and report functions.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
python3 workflows/validate_weekly_report_workflow.py
→ OK brasaland-monday-leadership-report.n8n.json
  nodes=23
  schedule=0 7 * * 1 timezone=America/Bogota active=false
  sample COP purchase=1000.00 USD purchase=50.00
  chain-week instants checked=7
python3 -m pytest tests/test_n8n_weekly_workflow.py -q → 1 passed
```

## Latest Next.js portal (`cursor/nextjs-brasaland-portal-9a60`)

Department served: **Marketing** (Camila Ospina — digital Brasa Points) + **Restaurant Operations** (Felipe Guerrero — sales per location in COP and USD) + **Executive** (Mariana Restrepo — chain totals in both currencies). The portal calls Technology’s customers and sales nouns when `BRASALAND_DATA_SOURCE=live`. Before this merge those routers were **missing** on the branch, so the default is a typed fixture client. This does not complete a live POS or a digital wallet.

- App: `uis/portal` (Next.js App Router, TypeScript). Routes `/`, `/points`, `/points/[customerId]`, `/ops/sales`.
- Client: `GET /customers`, `GET /customers/{id}`, `GET /sales` (`location_id` + `currency`). Fallback when the live call fails. Staff JWT via `BRASALAND_API_TOKEN` (not committed).
- Points math from `docs/company-knowledge-base/brasaland-loyalty-program.en.md` (10,000 COP or 10 USD = 1 point; Bronze/Silver/Gold; redeem from 15 in steps of 5).
- Brand tokens match `uis/website` (charcoal, ember, Outfit, Source Sans 3).

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
Live mode matches draft central API shapes on `cursor/central-api-nouns-5989` (PR #89): `brasa_points_balance` + `loyalty_tier` + `order_history` without spend; `GET /sales` tickets (`amount`, `currency`, `location_id`, `occurred_at`) rolled up per location. `GET /sales/overview` location rows still accepted.
cd uis/portal && npm test → 16 passed (loyalty, COP/USD conversion, ticket rollup, stamp-card balance, env switch, fixture fallback)
cd uis/portal && npm run build → Next.js 15.5.26 compiled; routes / , /points , /points/[customerId] , /ops/sales
npm start → :3000
Browser: unknown email → not-found alert; ana.morales@guest.brasaland.example → balance 23, Silver, history, rewards
/ops/sales → chain COP $476,340,000 and chain USD $119,085.00; Florida filter → 6 Florida rows, Colombia hidden
Narrow viewport still shows the sales heading; console clear
```

Technology central API remains **incomplete** while menus/sales/customers/suppliers are `missing` on `services/api/app.py`. That sentence describes the portal run before the merge. After `origin/main` (`7b0a125`) those nouns, `POST /knowledge/query`, and `GET /realtime/ops-alerts/stream` are mounted with the portal.

## Latest central API nouns (`cursor/central-api-nouns-5989`)

Department served: **Technology** (Nicolás Park — locations, menus, sales, customers, suppliers on one server) + **Operations** (Felipe — per-location COP/USD tickets and a no-sales alert list) + **Procurement** (Lucía — ~20 suppliers and price history) + **Marketing** (Camila — CRM with a Brasa Points stamp-card balance) + **Executive** (Mariana — chain totals in COP and USD) + **Training** (Jake — same menu in all 14 kitchens).

Built on `main` (`a7c9bf9`), not draft PR #64. Routers: `services/api/menus.py`, `sales.py`, `customers.py`, `suppliers.py`. `app.py` only mounts them; reporting stays mounted. Seeded snapshot, not a live POS. Brasa Points stay physical stamp cards (`digital_loyalty=false`).

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
GET http://127.0.0.1:8000/docs → 200
locations=present
menus=present
sales=present
customers=present
suppliers=present
inventory=present
path_count=39
reporting paths still present
python3 -m pytest tests/test_central_api_domains.py -q → 7 passed
python3 -m pytest tests/test_users_api.py tests/test_error_handling.py -q → 27 passed
GET /menus/catalogue → 6 items, currencies COP+USD, location_count 14
GET /sales/overview without token → 401
GET /sales/overview with Bearer → 14 locations, 42 tickets, chain_total_cop=476340000, chain_total_usd=119085, florida_total_usd=53460
GET /customers/cus-001 → Brasa Points, brasa_points_balance=32, loyalty_tier=silver, digital_loyalty=false
GET /suppliers/overview → total_suppliers=20, colombia_count=10, florida_count=10, price_alerts=8
```

Skill **passed** (criteria 1–4 and 6). Criterion 5: locations, menus, sales, customers, and suppliers are **present**. That does not make POS integration, telemetry, or a digital loyalty wallet complete.

## Latest knowledge RAG (`cursor/knowledge-rag-query-34a7`)

Department served: **Training** (Jake Morrison — searchable standards) + **Technology** (Nicolás Park — one route on the central API) + **Executive** (Mariana can ask a standards question; this is not the chain-sales assistant).

Kept `data/process/rag.py` + `data/pipelines/rag.py` (collection `brasaland_kb`, allergen and COP/USD rules). Retired `scripts/rag.py` (it searched `company_knowledge_base`) by making it delegate here. `services/api/main.py` no longer imports a missing router; it starts the same central app. `POST /knowledge/query` is `services/knowledge/routes.py`, included from `services/api/app.py`.

Default path needs no API key: local hashed embeddings and an extractive answer with cited chunks. `BRASALAND_RAG_BACKEND=qdrant` and `BRASALAND_RAG_LLM=openai` enable the vector store and chat model. Loyalty copy now matches `CONTEXT.md` (physical stamp cards; digital app not available yet).

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
GET http://127.0.0.1:8000/docs → 200
locations=present
menus=missing
sales=missing
customers=missing
suppliers=missing
inventory=present
knowledge=present
path_count=26
/knowledge/query in OpenAPI → True
POST /knowledge/query House Sauce → 200, soy + sulfites, source brasaland-menu-allergens.en.md
POST unrelated question → not enough information, sources=[]
python data/eval/eval_knowledge_qa.py → n=28 retrieval_hit_rate=1.000 answer_pass_rate=1.000
python -m pytest tests/test_knowledge_query.py -q → 14 passed
```

Skill **passed** (criteria 1–4 + 6). At the time of that run, Technology’s menus/sales/customers/suppliers were still `missing`. Those nouns are mounted together with `/knowledge/query` after the merge from `origin/main` (`#89`).

## Latest merge of #89 into knowledge query (`cursor/knowledge-rag-query-34a7`)

Department served: **Technology** (Nicolás Park — menus, sales, customers, suppliers, and `POST /knowledge/query` on one server) + **Training** (Jake Morrison — searchable standards stay mounted).

Merged `origin/main` (`5751231`, PR #89) into this branch. `services/api/app.py` includes `menus`, `sales`, `customers`, `suppliers`, and `services.knowledge.routes`. Both Progress entries above are kept.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
GET http://127.0.0.1:8000/docs → 200
locations=present
menus=present
sales=present
customers=present
suppliers=present
inventory=present
knowledge=present
path_count=40
/menus /sales /customers /suppliers GET present
/knowledge/query POST present
python -m pytest tests/test_knowledge_query.py tests/test_central_api_domains.py -q → 21 passed
python -m pytest -q → 110 passed
```

Skill **passed** (criteria 1–4 and 6). Criterion 5: locations, menus, sales, customers, and suppliers are **present**, and `/knowledge/query` is present. That does not make POS integration, telemetry, or a digital loyalty wallet complete.

## Latest live no-sales alert (`cursor/realtime-no-sales-alert-198b`)

Department served: **Restaurant Operations** (Felipe Guerrero — alert when a location has no sales during opening hours) + **Technology** (Nicolás Park — real-time telemetry on the central API).

SSE on `GET /realtime/ops-alerts/stream` (Bearer JWT, `fetch` + `ReadableStream`). Detection lives in `services/api/no_sales.py`; the router is `services/api/no_sales_router.py`. Sales enter through `sales_events.record_sale` so a future `/sales` router can hook in without this channel owning that noun. OpenAPI paths do not contain `sales`, so the coverage script still reports `sales=missing`.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
GET http://127.0.0.1:8000/docs → 200
locations=present
menus=missing
sales=missing
customers=missing
suppliers=missing
inventory=present
path_count=28
/realtime/ops-alerts /realtime/ops-alerts/stream /realtime/ops-alerts/simulate present
GET /realtime/ops-alerts/stream without token → 401
python scripts/simulate_no_sales.py quiet --location co-med-centro → alert COP, quiet_minutes=31
python scripts/simulate_no_sales.py resume --location co-med-centro --amount 48000 --currency COP → status=cleared
NO_SALES_MONITOR=0 .venv/bin/python -m pytest tests/test_no_sales_alerts.py tests/test_users_api.py -q → 34 passed
node --experimental-strip-types --test uis/backoffice/tests/noSalesAlerts.test.ts → 8 passed
cd uis/backoffice && npm run build → tsc -b && vite build green
Browser http://127.0.0.1:5174/accessible (grader.ops@brasaland.test): Live → Simulate no sales → banner + list Medellín Centro COP, no reload → Record a sale (48000 COP) → row gone, “No open location is quiet right now.” Same flow at 390px width.
```

Skill **passed** (criteria 1–4 + 6). At the time of that run, Technology’s menus/sales/customers/suppliers were still `missing`. Those nouns, `POST /knowledge/query`, and the realtime router are mounted together after the merge from `origin/main` (`0813179`).

Draft PRs **#53** (SSE tickets) and **#54** (WebSocket knowledge chat) can be closed. This branch reuses the SSE shape (named events, JWT via fetch, Last-Event-ID, reconnect backoff) on current `main` for the no-sales alert. Those drafts target other features and have diverged from `main`.

## Latest merge of main into the no-sales alert (`cursor/realtime-no-sales-alert-198b`)

Department served: **Restaurant Operations** (Felipe Guerrero — live no-sales alert stays mounted) + **Technology** (Nicolás Park — locations, menus, sales, customers, suppliers, inventory, users, reporting, knowledge, and realtime on one server).

Merged `origin/main` (`0813179`, PR #93) into this branch. `services/api/app.py` includes the #89 routers, `services.knowledge.routes`, and `register_ops_alerts`. `locations.py` keeps `location_roster`, `all_locations`, and `get_location`. Progress keeps the central-API, knowledge, and no-sales entries.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
/locations /menus /sales /customers /suppliers /inventory /users present
/reporting/weekly-location-performance present
/knowledge/query present
/realtime/ops-alerts/stream present
path_count=43
NO_SALES_MONITOR=0 python -m pytest -q → 127 passed
cd uis/backoffice && npm run build → tsc -b && vite build green
node --experimental-strip-types --test uis/backoffice/tests/noSalesAlerts.test.ts → 8 passed
```

## Latest merge of main into the Next.js portal (`cursor/nextjs-brasaland-portal`)

Department served: **Marketing** (Camila Ospina — `/points` stays) + **Restaurant Operations** (Felipe Guerrero — `/ops/sales` stays beside the live no-sales alert) + **Technology** (Nicolás Park — seeded nouns, knowledge query, and realtime stream stay mounted).

Merged `origin/main` (`7b0a125`) into this branch. The only content conflict was `memory-bank/Progress.md`. Root package files, `.gitignore`, and CI did not overlap. `uis/README.md` keeps website, backoffice (including the no-sales alert), portal, and `web/`.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
NO_SALES_MONITOR=0 python -m pytest -q → 127 passed
cd uis/portal && npm ci && npm test → 16 passed
cd uis/portal && npm run build → Next.js 15.5.26; routes / , /points , /points/[customerId] , /ops/sales
```

## Latest merge of main into the Monday leadership workflow (`cursor/n8n-monday-leadership-report`)

Department served: **Executive** (Mariana Restrepo — Monday 07:00 America/Bogota report stays) + **Technology** (Nicolás Park — the workflow still reads the central reporting API that is mounted with the other routers).

Merged `origin/main` (`940987f`) into this branch. The only content conflict was `memory-bank/Progress.md`. Docs indexes for the central API, knowledge query, and no-sales alert stay, and `workflows/README.md` keeps the Monday report. The n8n export was not rewritten.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
python3 -c json.load(workflows/brasaland-monday-leadership-report.n8n.json) → name=Brasaland Monday leadership report nodes=23
python3 workflows/validate_weekly_report_workflow.py → OK schedule=0 7 * * 1 timezone=America/Bogota active=false
python3 -m pytest tests/test_n8n_weekly_workflow.py -q → 1 passed
NO_SALES_MONITOR=0 python -m pytest -q → 128 passed
```

## Latest sales feed into the no-sales alert (`cursor/sales-feed-no-sales-alert-d91e`)

Department served: **Restaurant Operations** (Felipe Guerrero — a real ticket clears a quiet location) + **Technology** (Nicolás Park — `POST /sales` on the central API calls `record_sale`).

`GET /sales` was read-only. `POST /sales` appends the ticket to the same in-memory list and calls `record_sale` in `services/api/sales_events.py`. Unknown locations are 404. A currency that is not the location's COP or USD is 400.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
NO_SALES_MONITOR=0 python -m pytest -q → 131 passed
node --experimental-strip-types --test uis/backoffice/tests/noSalesAlerts.test.ts → 8 passed
POST /sales co-med-centro 48000 COP during an open alert → 201, active alerts cleared, ticket on GET /sales
POST /sales before evaluate → no alert raised
POST unknown location → 404; Colombia location with USD → 400; EUR → 422; amount 0 → 400
```

## Latest nightly job control (`cursor/nightly-job-control-8382`)

Department served: **Technology** (Nicolás Park — telemetry stays on `public.telemetry_events`, and a background job has a status table) + **Restaurant Operations** (Felipe Guerrero — nightly copy of purchase, waste, and stockout events for the 14 locations).

Existing tables and names this change follows:

| Table | Time / identity fields already in use |
| --- | --- |
| `public.telemetry_events` | `id` uuid, `timestamp` timestamptz, `event_type`, `service`, `level`, `tags` jsonb |
| `public.telemetry_events_legacy` | `id`, `created_at`, `timestamp`, `event_type`, `tags` |
| `public.locations` | `id`, `country`, `currency` |
| `public.job_runs` | `job_name`, `target_date`, `status` (`pending` / `processing` / `completed` / `failed`), `started_at`, `finished_at`, `error_message`, `created_at` |

`scripts/nightly_export.py` resolves `target_date` from the CLI argument, else `TARGET_DATE`, else yesterday in UTC. It writes `data/raw/telemetry_YYYY-MM-DD.csv` from `telemetry_events.timestamp` only when that file is absent (audit snapshot; the pipeline reads the database). It then runs the Milestone 6 CLI `data/pipelines/pipeline.py` as a subprocess. Final status, `target_date`, `started_at` / `finished_at`, and `error_message` go to `public.job_runs` through `services/job_runner.py`. Schema: `data/pipelines/job_runs.sql` (Supabase migration `job_runs_control`). `reporting.pipeline_runs` is a different table. The trigger is the user crontab, not the FastAPI process.

Cron expression: `0 2 * * *` with `CRON_TZ=America/Bogota`.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
.venv/bin/python -m pytest tests/test_job_control.py tests/test_scripts_io.py -q → 18 passed
state machine: pending → processing → completed|failed, including target_date
two simultaneous claims: one processing row, the other failed (processing is the lock)
finally marks a failed execution so the row does not stay processing
CSV data/raw/telemetry_YYYY-MM-DD.csv contains telemetry_events columns for that UTC day
log line shape: asctime, level, job=nightly_export, status=processing|skipped|completed|failed|cancelled
INFO for start, finish, and duplicate skip; ERROR for exceptions
trigger remains OS crontab 0 2 * * * America/Bogota, not FastAPI
processing lock logs cancellation and exits 0 without create_run
completed (nightly_export, target_date) logs "skipped as a duplicate" and does not run the pipeline
pipeline failure calls mark_failed; the row does not stay processing
TARGET_DATE=2025-01-15 resolves that date; no env → yesterday UTC
export bounds 2026-10-12 → [2026-10-12T00:00:00Z, 2026-10-13T00:00:00Z) column=timestamp
existing data/raw/telemetry_YYYY-MM-DD.csv skips the export and still runs data/pipelines/pipeline.py
crontab -l → CRON_TZ=America/Bogota / 0 2 * * * … scripts/nightly_export.py
python scripts/nightly_export.py 18-09-2026 → STDERR YYYY-MM-DD, exit 1
Supabase public.job_runs accepts processing then completed (probe row removed)
```

## Latest centralized incident manager (`cursor/centralized-incident-manager-8ccc`)

Department served: **Restaurant Operations** (Felipe Guerrero — one panel for incidents at every branch) + **Executive** (Mariana Restrepo — open / category / branch totals) + **Technology** (Nicolás Park — routes on the central API, shared validation in `packages/shared/incident_rules.py`).

Historical rows come from `scripts/incidents-brasaland.csv` through `scripts/seed_incidents.py`. Analyzer rules reject 4 invalid rows. The other 96 map to model status and category counts from the incident-manager context (`open` 32, `resolved` 50, `discarded` 14, `customer_complaint` 48). Branch labels are the kitchen names (Medellín Centro, Central (Medellín / Miami), and the rest of the 15-value list). `source_incident_id` is only the seed idempotency key and is not returned by the API.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
python3 -m pytest tests/test_incident_manager.py tests/test_scripts_io.py tests/test_error_handling.py -q → 24 passed
python3 scripts/seed_incidents.py → Inserted: 96, Invalid CSV rows: 4, second run Already present: 96
GET /api/incidents/summary → total 96, open 32, resolved 50, discarded 14, customer_complaint 48 before the UI created extra rows
cd uis/backoffice && npm run build → tsc -b && vite build green
Browser :5174 login felipe.ops@brasaland.test → /incidents/new empty submit shows “Enter a short title.” and “Describe what happened.”; Branch origin highlights Medellín Centro
Save grill incident → confirmation, form clears; list shows In progress after the status select; Open filter hides that row
Totals on /incidents reload after a status change (Open 32→31, In progress 1→2)
```

## Latest public website Tailwind (`cursor/website-tailwind-fdaa`)

Department served: **Marketing** (Camila Ospina — Tailwind public site).

Merged draft Tailwind work onto current `main` for continued website milestones.
```

## Latest public website + Brasa Points form (`cursor/website-brasa-points-form-8ccc`)

Department served: **Marketing** (Camila Ospina — relaunch corporate site and capture Brasa Points signups).

Merged Tailwind draft onto `main`, then aligned landing copy to the web-fundamentals BRIEFING and added `/join` registration with dependent country → city → location fields and the required error/success messages. Schema.org Restaurant JSON-LD on home. Ordering disclaimer visible on form and contact.

```text
cd uis/website && npm run build → tsc -b && vite build green
npm run preview → / /locations /brasa-points /join → 200
```

## Latest website ES/EN + PageSpeed (`cursor/website-brasa-points-form-8ccc`)

Department served: **Marketing** (Camila Ospina — bilingual public site and a faster first load for the Brasa Points signup).

English stays the default. Header EN/ES writes `brasaland-lang` and `document.documentElement.lang`. English form errors stay the BRIEFING strings. Google Fonts and the Unsplash story photo are gone (system fonts, inline grill SVG). `uis/website/vercel.json` rewrites SPA routes when the Vercel project root is that folder. A repository-root `vercel.json` was tried and removed: commits `4a196a8`, `953d24f`, and `2ab31d1` failed every linked Vercel project (website, brasaland-website, backoffice, portal, web-incident-ui, agents) with no preview URL. PR #113 stays open. Production `brasaland-website.vercel.app` is still the older Next.js site (`/` 200, `/join` 404).

```text
cd uis/website && npm run build → tsc -b && vite build green
preview :4173 → / /locations /brasa-points /join → 200
headless Chrome → EN headline “The taste of the grill, in every bite”; ES “El sabor de la parrilla, en cada bocado”
empty /join submit EN → “Enter your full name (first and last name)”; ES → “Escribe tu nombre completo (nombre y apellido)”
resource entries → only /assets/*.js and /assets/*.css (no fonts.googleapis, no images.unsplash)
mobile 390px home → documentElement.scrollWidth within the viewport; header height 69px
npx lighthouse http://127.0.0.1:4173 → performance 1.00, accessibility 0.96, LCP 1.5s, CLS 0 (local preview, not field PageSpeed)
gh commit statuses 16ce614 → all six Vercel projects Deployment has completed (about 4:57 PM ET)
Preview (Vercel login wall): https://brasaland-website-git-cursor-w-63004b-rickycastro1940s-projects.vercel.app
Preview (Vercel login wall): https://website-git-cursor-website-bra-5955ff-rickycastro1940s-projects.vercel.app
GET https://brasaland-website.vercel.app/ → 200 older Next.js title; /join → 404 (production branch was not updated)
dig brasaland.com → Cloudflare NS only, no A or CNAME
```

## Latest public site restored to the photo build (`cursor/restore-photo-site-8ccc`)

Department served: **Marketing** (Camila Ospina — the public site guests actually see).

The dark Vite page on `www.brasalandrestaurant.com` replaced the earlier multi-page site. That earlier build is commit `2465196` and is still the GitHub Pages site. Production now copies `uis/website-classic/` (photos, menu, locations, loyalty, allergens, supplier application, EN/ES, table-request chat). `/join`, `/locations`, `/brasa-points`, and `/menu` map to those pages. Schema.org URLs use `https://www.brasalandrestaurant.com`.

```text
sh scripts/build-website.sh → Published classic Brasaland site (23 files)
python3 -m http.server 4188 --directory dist
GET / → 200, title “Brasaland — Grilled food in Colombia and Florida”, sirloin photo in the hero
GET /menu.html /locations.html /loyalty.html /allergens.html /application.html /404.html → 200
headless Chrome home → flame logo, sirloin photo, Menu / Locations / Brasa Points / Allergens / Supplier apply, ES, Reserve
headless Chrome /menu.html → six dish photos (sirloin, ribs, chicken, salad, arepa, house sauce)
vercel.json maps /join and /brasa-points to loyalty.html, /locations to locations.html, /menu to menu.html
```

## Latest public-site snapshot (`cursor/public-site-snapshot-8ccc`)

Department served: **Technology** (Nicolás Park — a pipeline beside the weekly cost load) and **Marketing** (Camila Ospina — guest menu and location copy).

The job reads only `brasalandrestaurant.com` (or a local test host). Static HTML, no login, no other sites. Output is JSON Lines plus SQLite. Public location labels on that page are not the 14 API location ids.

```text
python3 -m pytest tests/pipelines/test_public_site_snapshot.py -q → 4 passed
python3 -m data.pipelines.public_site_snapshot --jsonl /tmp/brasaland-public.jsonl --sqlite /tmp/brasaland-public.sqlite3 --delay 0.3
→ 23 records: 5 pages, 6 menu dishes (Grilled Sirloin through House Sauce), 12 public location rows (11 COP, 1 USD)
```

## Latest guest menu card (`cursor/expand-public-menu-f173`)

Department served: **Marketing** (Camila Ospina — the public menu guests read). Technology keeps the same catalogue on `GET /menus` for all 14 kitchens.

The published photo site and the chain catalogue now share one longer grilled card: the original six plates plus picanha, pork loin, chorizo, fried yuca, ripe plantain, grilled corn, chimichurri, and vinagrete. Every item has a COP list price, a USD list price, allergen copy in English and Spanish, and availability in Colombia and Florida. Desserts and drinks stay off the card because those categories are not on the catalogue. List prices are the card, not a live register total.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
GET http://127.0.0.1:8000/docs → 200
locations=present
menus=present
sales=present
customers=present
suppliers=present
inventory=present
path_count=49
GET /menus/catalogue → 14 items, currencies COP+USD, location_count 14, categories main/side/sauce
python3 -m pytest tests/test_public_menu.py tests/test_central_api_domains.py::test_menus_are_public_and_priced_in_cop_and_usd -q → 3 passed
GET http://127.0.0.1:4188/menu.html → 200, 14 menu rows, COP and USD on each
headless Chrome desktop /menu.html shows grill, sides, and sauces with prices
headless Chrome ES toggle → “Qué cocinamos”, Picanha a la brasa, Yuca frita, Chimichurri
mobile 390px → 14 dishes and 14 price lines; menu rows stay inside the viewport
```

## Latest menu photos (`cursor/menu-item-photos-94db`)

Department served: **Marketing** (Camila Ospina — the public menu guests read). Dishes, COP and USD list prices, allergen lines, and Colombia/Florida availability are unchanged.

Eight plates on `menu.html` had a placeholder mark and no file: Grilled Picanha, Grilled Pork Loin, Grilled Chorizo, Fried Yuca, Grilled Ripe Plantain, Grilled Corn, Chimichurri, and Vinagrete. Each now uses the same `img` markup as the six plates that already had photos (`images/menu-<id>.jpg`, 1200×800, English `alt` plus `data-i18n-alt` so Spanish switches with the page). The home page still shows only its original six-photo sample.

```text
python3 -m pytest tests/test_public_menu.py -q → 3 passed
GET http://127.0.0.1:4188/menu.html → 200
14 menu rows, each with an image that decoded to 1200×800
ES toggle → “Qué cocinamos”; new alts include “Picanha a la brasa con costra de sal”, “Yuca frita crujiente”, “Chimichurri de perejil, ajo y ají”, “Vinagrete de tomate, cebolla y pimentón”
Prices and allergen lines unchanged (COP $62.000 / USD $24 picanha through COP $3.500 / USD $2 vinagrete)
GET /images/menu-grilled-picanha.jpg and the other seven new files → 200
```

Lazy images below the first screen stay blank until they scroll into view. That is the same `loading="lazy"` treatment as chicken, salad, arepa, and house sauce. A 390px-wide header is 23px wider than the viewport; the menu rows themselves are not the overflowing element.

## Advantage AI site look (2026-11-09, 10:58 AM ET)

Not a Brasaland department item. The coverage table above is unchanged. `uis/advantage-ai/` is a separate static redesign of advantageaisolutions.pro (enterprise page structure, Advantage copy and endpoints). It does not replace `uis/website-classic/`.

```text
node uis/advantage-ai/server.mjs
GET / /services /contact /styles.css → 200
POST /api/contact empty → 422 “Please add your name, a valid email and your workflow bottleneck.”
POST /api/contact honeypot → 200 {ok:true} (no production lead)
POST /api/chat invoice question → curated_retrieval, source https://advantageaisolutions.pro/services#document-parsing
Headless Chrome: home, problem grid, assistant answer, services modules, contact error, 390px menu
node --test uis/advantage-ai/api/contact.test.mjs
# 4 passed. Incomplete form → 422. Honeypot → 200 with no socket.
# Mailbox is fixed as info@advantageaisolutions.pro. Missing SMTP_PASS forwards to the live /api/contact (mocked in test).
# Local SMTP sink receives From/To info@advantageaisolutions.pro and Reply-To the visitor.
node uis/advantage-ai/build.mjs
# 5 passed, then dist for info@advantageaisolutions.pro via smtp.hostinger.com:465
# Built server :4174 GET / /services /contact /sitemap.xml → 200; unknown path → 404 page; empty contact POST → 422
```

## Portfolio README (2026-12-18, 6:05 PM ET)

Technology (documentation). The coverage table is unchanged. The root `README.md` now presents the Brasaland AI Platform: what was built, an architecture diagram, run steps and the test command. The original 4Geeks template guide moved to `docs/TEMPLATE_GUIDE.md`. Two stray files were removed from the root: `-R | grep briefing` and the `.CONTEXT.md.swp` editor swap file.

```text
python -m pytest -q
# 166 passed, 3 warnings
```

## Untrack root node_modules (2026-12-23, 5:35 PM ET)

Technology (repository hygiene). The coverage table is unchanged. The 688 files in the root `node_modules/` are no longer committed; `.gitignore` already excluded the folder. `npm ci` reinstalls the same packages from `package-lock.json`.

```text
npm run build
# Published classic Brasaland site (31 files), identical dist with and without the committed folder
```

## Latest supplier approval handoff (`cursor/supplier-approval-agents-b651`)

Department served: **Procurement** (Lucía Fernández — review an incoming supplier before it joins the directory) + **Restaurant Operations** (Felipe Guerrero — the Operations Agent writes the management summary, including health standards that protect the kitchens). Technology hosts `POST /suppliers/applications/review` on the central API. The same handoff is `python agent.py review-supplier`.

Three roles share one state object, in order: Supplier Agent parses the application (Colombia → COP, United States → Florida and USD); Compliance Agent calls `data.pipelines.rag.answer_question` (the `POST /knowledge/query` path) and applies a rule only when a retrieved chunk states it; Operations Agent writes approve / approve with conditions / reject for Lucía Fernández. The handoff is plain Python. LangGraph and CrewAI are not dependencies of this monorepo, and `agent.py` stays a manual Groq loop. Groq rewrites only the operations narrative when `BRASALAND_SUPPLIER_AGENTS=groq`.

The route does not insert a supplier row. The seeded directory is unchanged. Rebased onto `main` after the 14-plate guest menu (#124) and menu photos (#125).

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
GET http://127.0.0.1:8000/docs → 200
locations=present
menus=present
sales=present
customers=present
suppliers=present
inventory=present
path_count=50
/suppliers/applications/review present
/knowledge/query present
python3 -m pytest tests/test_supplier_approval.py tests/test_central_api_domains.py tests/test_public_menu.py -q → 20 passed
Colombia proteins, 8% surcharge, INVIMA cited → decision=approve, currency=COP, sources include brasaland-supplier-ordering.en.md and brasaland-menu-allergens.en.md
United States packaging → decision=approve, market=Florida, currency=USD
Guarantee of zero cross-contamination → decision=reject, allergen guide cited
Empty retrieval → approve_with_conditions, no invented 8% or INVIMA pass
python3 agent.py review-supplier (Florida packaging) → exit 0, roles supplier, compliance, operations
```

Skill **passed** (criteria 1–4 and 6). Criterion 5: locations, menus, sales, customers, and suppliers are **present**. That does not make POS integration, live invoices, or a digital loyalty wallet complete.

## Latest supplier approval LangGraph (`cursor/supplier-approval-langgraph-ecc6`)

Department served: **Procurement** (Lucía Fernández — the approval summary she reads before a supplier joins the directory) + **Restaurant Operations** (Felipe Guerrero — the Operations node writes approve / approve with conditions / reject, including health standards that protect the kitchens). Technology hosts `POST /suppliers/applications/review`. The same graph is `python agent.py review-supplier`.

The three roles are LangGraph nodes on one state (`orchestration: langgraph`). Supplier parses the application (Colombia → COP, United States → Florida and USD). Compliance calls `data.pipelines.rag.answer_question` and applies a rule only when a retrieved chunk states it. Operations writes the decision. A promised zero cross-contamination risk is a reject. An emergency protein surcharge other than 8% is approve with conditions. Groq rewrites only the operations narrative when `BRASALAND_SUPPLIER_AGENTS=groq`. The inventory loop in `agent.py` is still a manual Groq client. `langgraph` is in `pyproject.toml`, `requirements.txt`, and `uv.lock` (1.2.20 on Python ≥ 3.10, 0.6.11 on Python 3.9). This branch starts from `cursor/supplier-approval-agents-b651` (PR 119) and should merge after that PR.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
GET http://127.0.0.1:8000/docs → 200
locations=present
menus=present
sales=present
customers=present
suppliers=present
inventory=present
path_count=50
/suppliers/applications/review present
/knowledge/query present
.venv/bin/python -m pytest tests/test_supplier_approval.py tests/test_central_api_domains.py -q → 18 passed
Colombia proteins, 8% surcharge, INVIMA cited → decision=approve, currency=COP
United States packaging → decision=approve, market=Florida, currency=USD, orchestration=langgraph
Guarantee of zero cross-contamination → decision=reject
Surcharge 12% → approve_with_conditions, condition text includes 8%
Empty retrieval → approve_with_conditions, no invented 8% or INVIMA pass
.venv/bin/python agent.py review-supplier (Florida packaging) → exit 0, roles supplier, compliance, operations, orchestration langgraph
```

Skill **passed** (criteria 1–4 and 6). Criterion 5: locations, menus, sales, customers, and suppliers are **present**. That does not make POS integration, live invoices, or a digital loyalty wallet complete.

## Latest Groq LLMOps (`cursor/groq-llmops-guardrails-83a3`)

Department served: **Technology** (Nicolás Park — telemetry on the Groq inventory assistant). The same rail keeps Operations questions on restaurant work and blocks proprietary supplier commercial terms (Procurement).

`agents/llmops/` wraps each Groq `chat.completions` call. Latency and token usage are recorded in memory always. When `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are set, those records plus a `user-feedback` score (`/feedback up|down`) post to Langfuse’s ingestion API. Missing keys are a no-op: no network call, the agent still runs. Answers are checked with a Llama Guard-style policy (`safe` / `unsafe`, `S1` off-topic, `S2` proprietary supplier data) before and after the model call. `BRASALAND_LLAMA_GUARD_MODEL` adds a Groq-hosted Llama Guard pass; if that call fails, the local policy still stands. This is not location POS telemetry.

```text
python3 -m pytest tests/test_llmops.py -q
# 28 passed
# re-run after merging origin/main (menu PRs 124 and 125): 28 passed
```

## Latest hybrid Qdrant retrieval (`cursor/qdrant-hybrid-rerank-75f6`)

Department served: **Technology** (Nicolás Park — the knowledge index behind the central API). The same query serves **Training** (Jake Morrison — allergen, waste, ordering, and Brasa Points standards) and **Restaurant Operations** (Felipe Guerrero — location managers asking those standards). There is no separate sales-review corpus; `scripts/rag.py` used to search a different collection with a generic sales prompt and now delegates to this index.

`BRASALAND_RAG_BACKEND=qdrant` fuses named vectors `dense` (cosine) and `bm25` (term counts, Qdrant `Modifier.IDF`) with reciprocal rank fusion, then re-ranks. `COHERE_API_KEY` calls Cohere Rerank (`rerank-v3.5`). With no key, a local pairwise scorer runs and the query still returns cited chunks. No new package was added. Reindex `brasaland_kb` so the collection has both named vectors.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
GET http://127.0.0.1:8000/docs → 200
locations=present
menus=present
sales=present
customers=present
suppliers=present
inventory=present
knowledge=present
path_count=49
/knowledge/query present
python3 -m pytest tests/test_hybrid_retrieval.py tests/test_knowledge_query.py -q → 21 passed
python3 data/eval/eval_knowledge_qa.py → n=28 retrieval_hit_rate=1.000 answer_pass_rate=1.000
```

Skill **passed** (criteria 1–4 and 6). Criterion 5: locations, menus, sales, customers, and suppliers are **present**. That does not make POS integration or a live invoice feed complete.

Brought this branch up to date with `main` after menu PRs #124 and #125. The only conflict was this file. Hybrid dense + BM25 search and the cross-encoder re-rank are unchanged. The allergen standard now includes the eight added plates; the golden set still hits.

```text
python3 -m pytest tests/test_hybrid_retrieval.py tests/test_knowledge_query.py tests/test_public_menu.py -q → 24 passed
python3 -m pytest tests/test_central_api_domains.py::test_menus_are_public_and_priced_in_cop_and_usd -q → 1 passed
python3 data/eval/eval_knowledge_qa.py → n=28 retrieval_hit_rate=1.000 answer_pass_rate=1.000
```

## Latest guest concierge (`cursor/streaming-concierge-f888`)

Department served: **Restaurant Operations** (Felipe Guerrero — an order names one of the 14 kitchens and the currency that kitchen charges) + **Marketing** (Camila Ospina — a guest can ask the menu, an allergen, or place an order, including a voice clip) + **Technology** (Nicolás Park — tokens on the existing WebSocket event contract and the `/realtime` SSE path).

The concierge reads `services/api/menus.py` and `services/api/locations.py`. It does not write `POST /sales`. `WS /concierge/ws` sends `token_chunk` and accepts `interrupt`, the same bidirectional shape as `WS /knowledge/ws`. `GET /realtime/concierge/stream` uses `id` / `event` / `data`, keep-alive comments, and `Last-Event-ID`, the same shape as `GET /realtime/ops-alerts/stream`. `POST /concierge/transcribe` calls `BRASALAND_AUDIO_MODEL` only when `BRASALAND_AUDIO_API_KEY` is set. With no key the typed order is returned as `text_fallback` and audio bytes are not sent to a model.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
GET http://127.0.0.1:8000/docs → 200
locations=present
menus=present
sales=present
customers=present
suppliers=present
inventory=present
path_count=55
/realtime/concierge/stream present
/realtime/ops-alerts/stream present
NO_SALES_MONITOR=0 python3 -m pytest tests/test_concierge.py tests/test_websocket_chat.py tests/test_no_sales_alerts.py -q → 40 passed
POST /concierge/transcribe without a key → mode=text_fallback, transcript echoed, audio model not called
POST /concierge/sessions then House Sauce → soy, sulfites, 4,000 COP and 2.00 USD, cross-contamination never guaranteed
Browser http://127.0.0.1:8000/concierge/ → Start conversation → allergen answer streams into the bubble → two sirloin at Medellín Centro shows 96,000 COP (listed at 36.00 USD) → confirm places the guest order → voice file with no key shows “No audio key is set. Type the order instead.”
Narrow viewport 390px: document scroll width stays within the viewport
```

Skill **passed** (criteria 1–4 and 6). Criterion 5: locations, menus, sales, customers, and suppliers are **present**. A live POS feed and a digital Brasa Points wallet are still open.

## Latest merge of the 14-dish menu into the concierge (`cursor/streaming-concierge-f888`)

Department served: **Marketing** (Camila Ospina — the 14 photographed plates stay on the public card and on `GET /menus`) + **Restaurant Operations** and **Technology** (the guest concierge still streams COP/USD answers, allergens, and orders, and still falls back to typed text when no audio key is set).

`origin/main` (`9803f7c`, PRs #124 and #125) merged into this branch. The only conflict was `memory-bank/Progress.md`. The catalogue in `services/api/menus.py` and the eight new photos were kept as main wrote them. The concierge still reads that catalogue rather than a private six-dish list.

```text
NO_SALES_MONITOR=0 python3 -m pytest tests/test_concierge.py tests/test_public_menu.py tests/test_central_api_domains.py tests/test_websocket_chat.py tests/test_no_sales_alerts.py -q → 50 passed
GET /menus catalogue length stays 14, including grilled-picanha through vinagrete
POST /concierge/transcribe with no BRASALAND_AUDIO_API_KEY → text_fallback
```

## Latest demand forecast (`cursor/predictive-inventory-loyalty-41bd`)

Department served: **Restaurant Operations** (Felipe Guerrero — next-day peak hour and protein/produce for each kitchen) + **Procurement** (Lucía Fernández — those kilograms rolled up for Colombia in COP and Florida in USD). Technology hosts `GET /forecasts/demand` on the central API. Brasa Points in the payload are expected stamp-card points (about 60% of customers do not use the card). `digital_loyalty` stays false.

Mocked history (180 days, 14 locations) is fit with scikit-learn `Ridge` in `data/pipelines/demand_forecast.py`. Features: location, hour, day of week, a local holiday flag (Colombia and Florida calendars differ), temperature, and rain. Not a live POS, weather, or invoice feed. Dependency: `scikit-learn>=1.5.0` in `pyproject.toml`, `requirements.txt`, and `uv.lock` (joblib, scipy, threadpoolctl, narwhals come in with it).

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
GET http://127.0.0.1:8000/docs → 200
locations=present menus=present sales=present customers=present suppliers=present inventory=present
path_count=50
/forecasts/demand present
GET /forecasts/demand?date=2026-11-09 without token → 401
GET /forecasts/demand?date=2026-11-09&location_id=us-mia-brickell with Bearer → 200
  1 location, USD, peak 19:00-20:00 local, beef_kg=4.08, brasa_points=120.7, purchase_usd=72.63
python3 -m data.pipelines.demand_forecast --date 2026-11-09 --location co-med-centro
  COP, peak 19:00-20:00 local, beef 3.44 kg, chicken 2.23 kg, pork 2.43 kg, greens 1.22 kg, purchase_cop=175544, points=410.3, rain=true
python3 -m pytest tests/pipelines/test_demand_forecast.py tests/test_demand_forecast_api.py -q → 10 passed
```

Holiday and weather checks in the unit test hold temperature and the other flags fixed: a holiday scores higher covers, beef, greens, and Brasa Points than the same Monday without the holiday; rain and higher temperature score lower covers.

## Latest sales forecast (`feature/sales-forecast-model`)

Department served: **Executive** (Mariana Restrepo — whether chain sales for the coming months are predictable before a dashboard) + **Restaurant Operations** (Felipe Guerrero — purchasing ahead of covers) + **Procurement** (Lucía Fernández — volume ahead of meat buys).

Official series `data/raw/brasaland_sales.csv` (120 consolidated months, 2016-01 through 2025-12; not regenerated). Causal lags, a shifted rolling mean/std, and month sin/cos. Random forest predicts the year-over-year factor; dollars are that factor times the same month last year. Train cutoff stays 2024 after the 12-month warmup. Seed 42. Illustrative COP uses 1 USD = 4,000 COP.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
uv run python -m pytest tests/pipelines/test_sales_forecast_split.py tests/pipelines/test_sales_forecast_features.py -q → 9 passed
uv run python -m pytest test/pipelines/test_split.py -q → 2 passed
  train years {2016..2023} disjoint from test years {2024, 2025}; no shared months
CSV header matches CONTEXT-company.md monthly sales columns (month, revenue_usd, covers_served, avg_ticket_usd, market)
Blank cells dropped before the split; StandardScaler fit on training years only
Model is scikit-learn RandomForestRegressor. Choice (explainability, 120-month sample, tuning time) and why a low MSE is not enough: data/eval/sales_forecast/README.md
Chart with tree variability vs 2024–2025 actuals: data/eval/sales_forecast/forecast_vs_actual.png
uv run python scripts/train_sales_forecast.py
→ test 2024-01..2025-12 (24 months); train 2017-01..2023-12 (84 months)
  MSE=1,274,710,813 USD²  RMSE=35,703 USD  MAPE=3.8%
  PSI (year-over-year factor)=0.356  PSI (dollar level)=8.612
  Gini=0.730  K²=0.114 (p=0.945)
  December seasonal component +128,096 USD; January -90,682 USD
```

Dollar-level PSI is high because growth puts most test months in the top training decile. The seasonal shape (January dip, December peak) is unchanged, so this is not a call to throw the model out. Smart ordering and a live executive dashboard are still open.

## Latest regression evaluation (`feature/regression-model-eval`)

Department served: **Restaurant Operations** (Felipe Guerrero — a low December forecast stocks the kitchens out) + **Executive** (Mariana Restrepo — whether the monthly forest is fit to trust before a dashboard) + **Procurement** (Lucía Fernández — waste from ordering too much is the smaller miss).

Evaluated the existing scikit-learn random forest on 2016–2023 only. `TimeSeriesSplit` with 5 folds of 12 months. Validation features never read that window's actual revenue. Primary metric is RMSE because underestimating a peak month is the costlier error in `CONTEXT-company.md`.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
uv run python -m pytest tests/pipelines/test_temporal_cv.py -q → 4 passed
  a later fold's validation indexes are all after the earlier fold
  diagnosis in data/eval/evaluation_report.md: overfitting
  action: max_depth 4 → 3 and min_samples_leaf 2 → 4
  TimeSeriesSplit n_splits=5; folds stay chronological; validation actuals do not enter lags
  validation RMSE reported as 37,524 ± 9,590 USD
.github/workflows/sales-forecast-eval.yml runs that same pytest on pull requests to main
uv run python scripts/evaluate_sales_model.py
→ diagnosis=overfitting
  validation RMSE 37,524 ± 9,590 USD
  validation MAE 31,656 ± 9,472 USD
  longest prefix train RMSE 15,710 vs next-12-month RMSE 54,797 (ratio 3.49)
```

Corrective action in `data/eval/evaluation_report.md`: lower `max_depth` from 4 to 3 and raise `min_samples_leaf` from 2 to 4. Do not add depth and do not add the 2024–2025 holdout to training.

## Latest Building Bullet-Proof Applications redo (`cursor/bullet-proof-auth-tests-3d99`)

Department served: **Technology** (Nicolás Park — AUTH-088 unit coverage on staff JWT so Operations/Executive consoles trust register, login, and token sessions).

Prior `auth-unit-tests` submission left `TESTING.md` empty and the three endpoint modules uncollectable (unclosed dict literals / broken imports). This redo adds collectable suites and documents the plan + coverage command.

| Auth endpoint | Module | Happy / edge / failure |
| --- | --- | --- |
| `POST /auth/register` | `tests/test_register.py` | session + hash + first admin / email case + second member / duplicate + short password |
| `POST /auth/login` | `tests/test_login.py` | known password / mixed-case email / unknown≈wrong password + inactive staff |
| `POST /auth/token` + JWT | `tests/test_token.py` | form token `sub`=user id / mixed-case username / wrong password, expired JWT, wrong secret, inactive |

AI-assisted case (documented in `TESTING.md`): unknown email and wrong password must both refuse a session without revealing whether the mailbox exists (`test_login_denies_unknown_email_and_wrong_password_the_same_way`).

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
NO_SALES_MONITOR=0 .venv/bin/python -m pytest tests/test_register.py tests/test_login.py tests/test_token.py -v → 14 passed
NO_SALES_MONITOR=0 .venv/bin/python -m pytest tests/test_register.py tests/test_login.py tests/test_token.py tests/test_users_api.py --cov → 31 passed; auth.py 98% + users.py 92% (93% total, fail_under=70)
```

## Clean install and public site (2026-12-23, 6:50 PM ET)

Technology (install and documentation) and Marketing (public site). The coverage table is unchanged. `requirements.txt` now lists `prefect` and `supabase`; `pyproject.toml` now lists `openai`, `python-multipart` and `uvicorn`. The lockfile moves Prefect, FastAPI and Starlette to versions that work together. The guest homepage no longer shows the "Run locally in Codespaces" developer section. The root `README.md` covers the features merged today.

```text
pip install -r requirements.txt pytest && python -m pytest -q
# 263 passed (new environment, Python 3.11)
uv sync --frozen && python -m pytest -q
# 263 passed (new environment, Python 3.11)
uvicorn api.app:app → GET /docs → 200
```

## Latest telemetry event capture (`cursor/telemetry-event-capture-02f6`)

Department served: **Technology** (Nicolás Park — real-time telemetry on the central API) + **Restaurant Operations** (Felipe Guerrero — kitchen stock corrections on the existing inventory panel).

`POST /telemetry/events` is mounted from `services/api/routers/telemetry.py` on `uvicorn api.app:app`. It checks the Phase 1 envelope (`eventID`, `Event_type`, `SchemaVersion` 1, `source`, `tags`) and logs the count plus each `Event_type`. It does not persist. The backoffice `TelemetryService` is the only telemetry sender: queue of 20 or 10 seconds, three retries, `sendBeacon` on hide. Staff session id is minted at login. Sixteen mandatory events fire from real writes: kitchen stock, a sale ticket (`dine_in` stays the default stored channel and maps to `in_store` on `sale_completed`), an inbound supplier line, a customer preference, a menu suggestion, people facts, and recipe publish/ack. `location_sales_silence_detected` stays with the silence monitor (live window is 30 minutes; the schema const is 45). `weekly_report_dispatched` stays with the Monday email send; opening the report is not that send.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
curl -sS -o /dev/null -w docs http://127.0.0.1:8000/docs → 200
openapi path_count=44 locations=present menus=present sales=present customers=present suppliers=present inventory=present telemetry=present (POST /telemetry/events)
NO_SALES_MONITOR=0 python -m pytest -q → 140 passed
NO_SALES_MONITOR=0 python -m pytest tests/test_telemetry_stub.py tests/test_mandatory_capture.py -q → 9 passed
cd uis/backoffice && node --experimental-strip-types --test --test-concurrency=1 tests/telemetry.test.ts tests/noSalesAlerts.test.ts → 15 passed
cd uis/backoffice && npm run build → tsc -b && vite build green
Chrome DevTools POST http://127.0.0.1:8000/telemetry/events → 200 {"received":17}
API log 17:06:19 Telemetry stub received 17 event(s) (flow_step_recorded, section_viewed, api_latency_recorded)
```

Skill **passed** (criteria 1–4 and 6). Criterion 5: locations, menus, sales, customers, and suppliers are **present**, and `POST /telemetry/events` is present. The stub does not store events. That does not make POS integration or a digital loyalty wallet complete.

## Latest telemetry event storage (`cursor/telemetry-event-storage-46d7`)

Department served: **Technology** (Nicolás Park — real-time telemetry persisted on the central API). Stored `tags` keep Operations dimensions (`location_id`, `country`, `currency`) for the 14 locations.

`POST /telemetry/events` still accepts `{ "events": [...] }` as raw items. Each item is checked with `TelemetryEvent.model_validate`. Valid rows go to `public.telemetry_events` in one PostgREST insert. The response is `{received, stored, rejected}`. A batch with no valid events does not insert. A missing `SUPABASE_URL` or `SUPABASE_SERVICE_ROLE_KEY` returns 503 at request time. `TelemetryEvent` and `uis/` are unchanged. Mapping is in `docs/telemetry/telemetry-plan.md`. Migration: `supabase/migrations/20261006000000_telemetry_events.sql`.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
curl -sS -o /dev/null -w docs http://127.0.0.1:8000/docs → 200
openapi path_count=58 locations=present menus=present sales=present customers=present suppliers=present inventory=present telemetry=present (POST /telemetry/events)
NO_SALES_MONITOR=0 python3 -m pytest -q → 146 passed
NO_SALES_MONITOR=0 python3 -m pytest tests/test_telemetry_storage.py tests/test_telemetry_stub.py -q → 9 passed
cd uis/backoffice && npm run build → tsc -b && vite build green
cd uis/backoffice && node --experimental-strip-types --test --test-concurrency=1 tests/telemetry.test.ts tests/noSalesAlerts.test.ts → 15 passed
git diff --stat cursor/telemetry-event-capture-02f6 -- uis services/api/telemetry_schemas.py → empty
services/api/scripts/send_mixed_batch.sh → 200 {"received":4,"stored":3,"rejected":1}
mock PostgREST received exactly one POST /rest/v1/telemetry_events for that batch (3 rows: sale_completed value 48000 COP co-med-centro, api_latency_recorded value 180, client_exception_caught level error)
text/plain beacon body → 200 {"received":2,"stored":1,"rejected":1}
POST {} → 422
```

Skill **passed** (criteria 1–4 and 6). Criterion 5: locations, menus, sales, customers, and suppliers are **present**, and `POST /telemetry/events` stores valid events. The live Supabase project was not queried in this run (service-role credentials were not available). That does not make POS integration or a digital loyalty wallet complete.

## Live Supabase verification of telemetry storage (`787c7cd`, then `search_path`)

Department served: **Technology** (Nicolás Park — the collector rows are in the live `public.telemetry_events` table).

A separate run, with no code changes at `787c7cd`, loaded the real backoffice in headless Chromium and posted `services/api/scripts/send_mixed_batch.sh`. There is no seed login; the run registered a local demo staff user with `POST /auth/register`. The table held 61 rows: 58 from the browser and 3 from the mixed batch. Mixed batch response: `{"received":4,"stored":3,"rejected":1}`. Business rows include `inbound_order_created` ×2, `sale_completed` ×2, `ingredient_price_variance_detected` ×2, and `stock_count_adjusted` ×1 (the −2 kitchen correction). There is no outbound order endpoint or form, so there is no `outbound_order_created` row. Location tags on the Medellín Centro sales and inbound lines are `co-med-centro`, Colombia, COP, `America/Bogota`. PATCH and DELETE through PostgREST both returned HTTP 400 `P0001` `telemetry_events is append-only`. The live function sets `search_path` to empty; the committed migration now does the same. Evidence images are under `docs/screenshots/`. `rows.json` was checked (no keys, no email addresses) and was not committed.

```text
mixed batch → {"received":4,"stored":3,"rejected":1}
live rows → 61 (58 browser + 3 script)
PATCH and DELETE → 400 P0001 telemetry_events is append-only
git diff --stat cursor/telemetry-event-capture-02f6 -- uis → empty
```

## Latest technical telemetry report (`cursor/telemetry-report-endpoint-2491`)

Department served: **Technology** (Nicolás Park — engineering health of the central API). The report does not answer Operations or Executive sales questions.

`services/telemetry/analysis.py` loads each metric with PostgREST filters (`event_type=in.(...)`, `timestamp=gte.`, `timestamp=lt.`). Those parameters are a SQL `WHERE` on the server (inclusive start, exclusive end, UTC). Pandas then extracts tag fields, drops null dimensions, converts `timestamp` with `pd.to_datetime(..., utc=True)`, groups, and aggregates. `GET /telemetry/report` resolves one window (default last 7 UTC days, remembered for 60 seconds) and caches the JSON for 60 seconds. Staff Bearer JWT matches the other internal routes. The backoffice page is `/telemetry`.

```text
head -n 5 CONTEXT.md → # Welcome to Brasaland
python3 -m pytest -q → 157 passed
python3 -m pytest tests/test_telemetry_report.py tests/test_telemetry_storage.py tests/test_telemetry_stub.py -q → 20 passed
cd uis/backoffice && npm run build → tsc -b && vite build green
cd uis/backoffice && node --experimental-strip-types --test --test-concurrency=1 tests/telemetry.test.ts tests/noSalesAlerts.test.ts → 15 passed
GET /telemetry/report without token → 401
bad dates → 422; missing SUPABASE_URL → 503
second identical report request inside 60s → no extra PostgREST GET
Browser /telemetry → period from/to, four metrics, empty window 2026-10-01..2026-10-06, Last 7 days restores bars, auth table 2026-10-06 50.0% (1/2), /accessible still loads
```

Skill **passed** (criteria 1–4 and 6). Criterion 5: locations, menus, sales, customers, and suppliers stay **present**. This run did not query the live Supabase project (no service-role key). A local PostgREST stand-in served the exported 61 rows so the dashboard could render. That does not make POS integration or a digital loyalty wallet complete.

## Telemetry brought onto current main (`feature/telemetry-on-main`, 2026-12-24)

Department served: **Technology** (Nicolás Park). Merges PR #102 and the capture and storage branches under it into `main` after the December merges. Both sets of routers are mounted. The two `.env.example` changes were left out because `AGENTS.md` protects those files.

```text
main before: 263 passed. This branch: 294 passed
cd uis/backoffice && npm run build → green; node telemetry + no-sales tests → 15 passed
GET /docs → 200, path_count=73, locations/menus/sales/customers/suppliers/inventory/telemetry=present
GET /telemetry/report without a login → 401; POST /telemetry/events {} → 422; mixed batch without Supabase settings → 503
```

Not run: a write to the live Supabase project. `POST /telemetry/events` still needs no login (sign-in events come before a token), so `services/api/telemetry_limits.py` refuses more than 100 events or 256 KB per batch (413) and more than 120 batches a minute per caller address (429). The count is per API process. The insert runs in a worker thread so chat and alerts keep moving. `eval-type-backport` is installed on Python 3.9 only; without it the API does not import there. Developer approved the `pyproject.toml`, `requirements.txt` and `uv.lock` edits.

## Remove unused database module (2026-12-24, 9:45 AM ET)

Technology. The coverage table is unchanged. `services/api/database.py` ended mid-function and was not valid Python. Nothing imported it, so it is removed.

```text
python -m pytest -q
# 263 passed
```

## Telemetry review fixes (2026-12-24, 11:50 AM ET)

Technology. The coverage table is unchanged. An event with an impossible date, an unstorable character or an unknown type is now rejected alone, so it cannot make Supabase refuse the whole batch. The report reads past the 1,000-row Supabase page limit. People dates must exist on the calendar. Writing to the live Supabase project was not tested in this run.

```text
python -m pytest -q
# 297 passed (pip and uv installs, Python 3.11)
uis/backoffice: npm run build → green; telemetry and alert tests → 15 passed
```

## RFP workflow on current main (2026-12-24, 1:00 PM ET)

Marketing, Operations, Procurement, Training and the CEO. Staff upload a catering request at `/proposals`, each department signs off, and contracts above USD 50,000 a year also need the CEO. Rebuilt from pull request #44. Rules and templates only; no AI model is called.

Fixed while moving it: sample client data was hard-coded, a $140,000 contract could skip the CEO when "USD" was not written, no route needed a login, anyone could approve under another name, uploads had no limits, and one "request changes" left a ticket stuck for good. Setup is in `docs/rfp/README.md`.

```text
python -m pytest -q
# 653 passed (pip and uv installs, Python 3.11)
uis/backoffice: npm run build → green; node tests → 20 passed
npm run build → 31 files
Full approval path run on local Postgres and in a browser. Not run against live Supabase.
```

## Optional AI writer for RFP drafts (2026-12-24, 1:48 PM ET)

Marketing, Operations, Procurement and Training. With `RFP_DRAFT_WRITER=ai`, a model drafts each section from numbered request facts and company rules and cites them. Code refuses unknown sources, unsupported numbers, unrequested promises and unconfirmed capacity. After two refusals or an outage, the template is used and labelled. Off by default. Setup and limits are in `docs/rfp/README.md`.

```text
python -m pytest -q
# 684 passed (uv install, Python 3.11)
uis/backoffice: npm run build → green; node tests → 21 passed
Drafted with a local Qwen2.5 7B model: marketing and procurement passed, operations fell back to the template.
Not run against Groq or openai/gpt-oss-120b.
```

## Replace the retired Groq model (2026-12-24, 7:49 PM ET)

Operations and Procurement. The inventory agent and the supplier approval summary defaulted to `llama-3.3-70b-versatile`, which Groq shut down for free and developer accounts on 2026-08-16. Both now share `openai/gpt-oss-120b` from `agents/groq_model.py`. `GROQ_MODEL` still overrides it.

```text
python -m pytest -q
# 659 passed (uv install, Python 3.11)
agent.py run against the local API with a stand-in for Groq: added stock, then listed low stock.
Not run against Groq itself.
```

## How to update this file

After a verified change, append evidence (command + result) and update the coverage table. Do not log plans that were not run.
