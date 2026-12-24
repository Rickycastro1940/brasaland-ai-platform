# `services` folder

This folder contains **all the backend services** (APIs and background workers) related to the company for the cross-functional AI Engineering project.

Each subfolder inside `services/` must correspond to **one specific service** (for example: `admin-api`, `data-processor-worker`) and include its own technical and functional documentation.

- **Main purpose**: to centralize all the backend logic, APIs, and queue consumers that support the company's use cases.
- **Recommendation**: document in this file (or in sub-READMEs) the services you add, their objective, the technology used, and how to run them.

The central FastAPI app is `services/api/app.py` (`uvicorn api.app:app`). It mounts locations, menus, sales, customers, suppliers (including `POST /suppliers/applications/review` for the Supplier → Compliance → Operations approval handoff), inventory, users, reporting, knowledge (`POST /knowledge/query`, `WS /knowledge/ws`), the guest concierge (`WS /concierge/ws`, `GET /realtime/concierge/stream`), realtime no-sales alerts (`GET /realtime/ops-alerts/stream`), demand forecasts (`GET /forecasts/demand`), the incident manager (`/api/incidents`), telemetry ingest (`POST /telemetry/events`, `TELEMETRY_ENDPOINT` in `services/api/config.py`), and the engineering report (`GET /telemetry/report`). The ingest route validates each envelope with `TelemetryEvent` and bulk-inserts valid rows into Supabase `public.telemetry_events`. The report reads that table through PostgREST (`event_type` and `timestamp` filters run as SQL `WHERE`) and caches the JSON for 60 seconds. Write-up: [`docs/telemetry/technical-report.md`](../docs/telemetry/technical-report.md). Run notes: [`services/api/README.md`](./api/README.md), [`services/concierge/README.md`](./concierge/README.md), [`docs/central-api.md`](../docs/central-api.md), [`docs/knowledge-rag.md`](../docs/knowledge-rag.md), [`docs/concierge.md`](../docs/concierge.md), and [`docs/realtime-no-sales.md`](../docs/realtime-no-sales.md). Ingest needs no login, so it is limited to 100 events and 256 KB per batch and 120 batches a minute per caller address (`services/api/telemetry_limits.py`, 413 and 429). Behind a proxy, set `FORWARDED_ALLOW_IPS` for uvicorn so callers are counted separately. A mixed-batch curl is `services/api/scripts/send_mixed_batch.sh`.

## Celery (Message Queues and Async Tasks)

- Config: `services/celery_app.py` — Redis via **`REDIS_URL`** as broker **and** result backend.
- Task: `services.tasks.run_weekly_pipeline` wraps the heavy `POST /reporting/pipeline-runs` ETL.
- Retries: `max_retries=3` with exponential `countdown` (`2 ** retries`).
- DLQ: after retries are exhausted, failures go to SQLite `data/celery_dead_letters.sqlite3`
  (`task_id`, `attempt`, `error_message`, `recorded_at`) via `services/dead_letter.py`.

```bash
# Infrastructure
docker compose up -d redis flower worker

# Or locally (Redis must be up)
export REDIS_URL=redis://localhost:6379/0
uv run celery -A services.celery_app worker --loglevel=info
```

Flower UI: http://localhost:5555 — queued / in-progress / completed tasks (worker uses `-E`).
Set `FLOWER_UNAUTHENTICATED_API=true` for local `/api/tasks` access. Demo tasks:
`services.tasks.flower_demo_succeed` / `services.tasks.flower_demo_fail`.

Task logs (every attempt): `task_id`, `attempt`, `status`, `duration_ms`; failures also include full `error=...`.

### API endpoints

- `POST /reporting/pipeline-runs` → enqueues `run_weekly_pipeline`, returns **202** `{"task_id": "..."}`
- `GET /tasks/{task_id}` → Redis/Celery status as
  `{"task_id": "...", "status": "pending|started|success|failure", "result": ...}`

## Job status control (nightly export)

`services/job_runner.py` is the status store for background jobs. It creates, updates, and queries `public.job_runs` (`create_run`, `mark_processing`, `mark_completed`, `mark_failed`, `has_processing_lock`, `has_completed_for_date`). A new row starts `pending`, then `mark_processing` moves it to `processing` (that status is the lock). A `processing` row for `nightly_export` cancels a second start. A `completed` row for that `job_name` and `target_date` skips the export. A failed execution is stored as `failed` with `error_message` so the row does not stay `processing`. Schema: `data/pipelines/job_runs.sql`.

The caller is `scripts/nightly_export.py`. OS crontab runs it (`0 2 * * *`, `America/Bogota`). It is not a FastAPI route and it is not started by `uvicorn`. See `infra/cron/brasaland-nightly-export.cron`.

## Guest concierge

`services/concierge/` streams menu, allergen, and order answers for a guest. `WS /concierge/ws` uses the same token events as the knowledge socket. `GET /realtime/concierge/stream` uses the same SSE frame as the no-sales alert. Voice orders call `BRASALAND_AUDIO_MODEL` only when `BRASALAND_AUDIO_API_KEY` is set; otherwise the guest sends text. Details: [`services/concierge/README.md`](./concierge/README.md).

## Live operations alerts

`services/api/no_sales_router.py` mounts `GET /realtime/ops-alerts/stream` on the central FastAPI app (`uvicorn api.app:app`). It tells Restaurant Operations when an open location has no sales during business hours. Details: [`docs/realtime-no-sales.md`](../docs/realtime-no-sales.md).

> _Spanish version: [README.es.md](./README.es.md)._
