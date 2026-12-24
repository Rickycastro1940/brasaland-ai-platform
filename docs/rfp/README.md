# Brasaland — Agentic RFP Workflow

| Part | Focus | Status |
| ---- | ----- | ------ |
| **1 of 3** | Intake & Routing | Implemented |
| **2 of 3** | Response generation | Implemented |
| **3 of 3** | Approval + final document | Implemented (`data/pipelines/rfp_approval/`) |

## What it does, and what it does not

- Intake reads the document with fixed rules. LangGraph runs the workflow: parallel sign-offs, pause and resume, and the CEO step.
- Drafts come from templates by default. With the AI writer on, a model writes each section and cites its sources.
- Drafts are internal working sections. A person must edit them before anything goes to a client.
- It handles food-service requests (catering, concession, co-branding). Anything else is discarded with a reason.
- COP budgets are converted at an illustrative 4,000 COP per USD, only to decide whether the CEO must sign.

## AI writer

Off by default. To turn it on, set `RFP_DRAFT_WRITER=ai` and `GROQ_API_KEY`.

1. The model receives numbered facts from intake (`R1`, `R2`) and numbered Brasaland rules (`P1`, `P2`). It never receives the uploaded file.
2. A strict schema fixes the headings and allows only source ids that exist.
3. Code then checks that every paragraph cites a source and every number appears in a source it cites. The existing readability, relevance and compliance checks run after that.
4. A refused draft gets one retry with the reasons. After that, or if the service is down, the section uses the template and the page says so.
5. Offer validity, price labels, brand pillars and the CEO notice are always written by code.

Code also refuses exclusivity, guarantees, discounts and similar promises that no cited source makes, any offer validity wording, and claims that Brasaland already has the staff or capacity when only the client's request is cited.

These are word and number checks. A sentence can still overstate its source in other words, so the approver must read every section.

Client name, location, scope, deadline and budget are sent to the model provider. Each request uses up to two model calls per department. `evaluation_results.draft_writer` records the writer, model, attempts and tokens.

## CONTEXT

Departments, owners, RFP format, arbitration, and seed PDFs: [`CONTEXT-rfp.md`](CONTEXT-rfp.md) (Milestone 9).  
Curriculum PDFs: [`rfp-requests/brasaland/`](../../rfp-requests/brasaland/).

**Part 3 sign-off (do not invent extra hierarchy):** each *active* department is approved by its named §2.1 owner (Camila Ospina, Felipe Guerrero, Lucía Fernández, Jake Morrison). Mariana Restrepo (CEO) is required only when estimated annual value exceeds USD $50,000.

**§7 arbitration** is a dedicated graph node with fixed trigger ids (`cost-vs-feasibility`, `setup-sla-breach`, `ceo-threshold`) — not LLM consensus.

**Part 3 HITL:** each pending department is a parallel `Send` branch; `interrupt()` pauses only that branch. Already-decided departments are not sent and are not blocked. A human decision is validated (`approve` / `reject` / `request_changes` and the named owner) then resumes that branch into `apply_approval` on the existing checkpoint — it does not restart from `load_handoff`.

**Completion:** while any department approval is pending, the ticket status is
`waiting_for_approval` and `GET .../final-document` is unavailable. Once every
active department has approved (and CEO when required), the synthesizer stores
the consolidated FinalDocument, sets status to `done`, and the document is
accessible. Details: [`data/pipelines/rfp_approval/COMPLETION.md`](../../data/pipelines/rfp_approval/COMPLETION.md).

**Cross-part continuity:** same `ticket_id` / `departments_needed` / metadata.
`GET /tickets/{id}` exposes `terminal` (= Part 1 intake finished) and
`pipeline_complete` (`done` / `discarded` / `failed`). Exhausted Part 2 drafts
keep section `approval_status=pending` for Part 3 HITL. Mid-Part-2 tickets
(`drafting` / `under_evaluation`) can resume generate without a status jump.

## Layout

| Piece | Location |
| ----- | -------- |
| Pipeline (Part 1) | `data/pipelines/rfp_intake/` |
| Pipeline (Part 2) | `data/pipelines/rfp_response/` |
| Pipeline (Part 3) | `data/pipelines/rfp_approval/` |
| API | `services/rfp/`, mounted on the central API (`api.app`) |
| Staff page | `/proposals` in the back office (`uis/backoffice/src/pages/ProposalsPage.tsx`) |
| CLI | `scripts/rfp_intake_smoke.py` · `scripts/rfp_response_smoke.py` · `scripts/rfp_approval_smoke.py` · `scripts/rfp_part3_e2e_simulated_approvals.py` |
| Stored uploads | `data/raw/rfp/<ticket_id>/` |

## API

- `POST /rfp/tickets` — multipart upload; returns `analyzing` (or sync result when `RFP_INTAKE_SYNC=1`)
- `GET /rfp/tickets/{ticket_id}` — poll until `intake_complete` / `discarded` / `failed` / Part 2–3 statuses
- `POST /rfp/upload` — alias for tickets (backoffice)
- `POST /rfp/tickets/{ticket_id}/generate-response` — Part 2: consume Part 1 handoff, draft + evaluate
- `POST /rfp/tickets/{ticket_id}/start-approval` — Part 3: HITL pause for named owners (+ CEO if required)
- `POST /rfp/tickets/{ticket_id}/approvals` — `{department_id, decision, approver}` (`approved` / `rejected` / `request_changes`)
- `POST /rfp/tickets/{ticket_id}/sections/{department_id}/revision` — `{draft_content}`; sends a section back for sign-off after changes were requested, and clears any CEO decision
- `GET /rfp/tickets/{ticket_id}/final-document` — CONTEXT §2.3 FinalDocument after `done`
- `GET /rfp/part3/queue` — tickets in `waiting_for_approval` / `needs_human_review`

Every route needs a staff login. Uploads are limited to 10 MB and PDF, Word, Markdown or text.

## Settings

| Setting | Purpose |
| --- | --- |
| `DATABASE_URL` | Postgres (Supabase) for tickets and paused approvals |
| `RFP_ALLOW_SQLITE=1` | Local use without Postgres |
| `RFP_APPROVERS` | One login per department, for example `marketing=a@example.com,ceo=b@example.com`. A department that is not listed cannot be approved. Departments: `marketing`, `operaciones`, `procurement`, `training`, `ceo` |
| `RFP_DEMO_APPROVALS=1` | Any signed-in user can approve for every department. Demo only, never in production |
| `RFP_DRAFT_WRITER=ai` | Turns the AI writer on. Needs `GROQ_API_KEY` |
| `RFP_DRAFT_MODEL` | Default `openai/gpt-oss-120b`. The model must support strict JSON schema |
| `RFP_DRAFT_BASE_URL`, `RFP_DRAFT_TIMEOUT` | Another OpenAI-compatible service, and seconds to wait (default 45) |

Reading PDF and Word files needs Python 3.10 or newer.

## Run it

```bash
uv run uvicorn api.app:app --reload --port 8000
npm --prefix uis/backoffice run dev   # then open /proposals
export RFP_INTAKE_SYNC=1 RFP_ALLOW_SQLITE=1
# Optional: RFP_CHECKPOINT_SQLITE=/tmp/rfp-approval-checkpoints.sqlite
uv run python scripts/rfp_intake_smoke.py
uv run python scripts/rfp_response_smoke.py
uv run python scripts/rfp_approval_smoke.py
# End-to-end (intake → generation → approval → completion on one ticket):
RFP_INTAKE_SYNC=1 RFP_ALLOW_SQLITE=1 uv run pytest tests/pipelines/test_rfp_e2e_full_pipeline.py -q
# Part 3 only — fixture + simulated programmatic approvals (no UI clicks):
RFP_ALLOW_SQLITE=1 uv run python scripts/rfp_part3_e2e_simulated_approvals.py --mode sequential
RFP_ALLOW_SQLITE=1 uv run pytest tests/pipelines/test_rfp_part3_simulated_approvals_e2e.py -q
uv run pytest tests/pipelines/test_rfp_*.py
```
