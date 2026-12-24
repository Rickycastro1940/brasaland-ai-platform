"""Thin HTTP routes for Brasaland RFP intake — logic in data/pipelines/rfp_intake."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from services.reporting.auth_deps import get_current_user

from data.pipelines.rfp_intake import IntakeResult, run_intake_from_bytes
from data.pipelines.rfp_intake.constants import (
    P1_TERMINAL,
    STATUS_ANALYZING,
    STATUS_DISCARDED,
    STATUS_DONE,
    STATUS_FAILED,
)
from services.rfp.access import read_document, require_signer
from services.rfp.store import (
    create_analyzing_ticket,
    get_ticket,
    list_tickets,
    save_intake_result,
    ticket_to_dict,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw" / "rfp"

# Staff login on every route.
router = APIRouter(prefix="/rfp", tags=["rfp-intake"], dependencies=[Depends(get_current_user)])


def _safe_filename(filename: str) -> str:
    return re.sub(r"[^\w.\-]+", "_", Path(filename).name)[:180] or "rfp.pdf"


def _persist_upload(ticket_id: str, raw: bytes, filename: str) -> Path:
    """Store upload under data/raw/rfp/<ticket_id>/ (runtime artifact)."""
    store = RAW_DIR / ticket_id
    store.mkdir(parents=True, exist_ok=True)
    path = store / _safe_filename(filename)
    path.write_bytes(raw)
    return path


def _run_pipeline_job(ticket_id: str, raw: bytes, filename: str, title: str | None) -> None:
    store = RAW_DIR / ticket_id
    try:
        result, pdf_path = run_intake_from_bytes(
            raw=raw, filename=filename, title=title, store_dir=store
        )
        try:
            rel = str(pdf_path.relative_to(REPO_ROOT))
        except ValueError:
            rel = str(pdf_path)
        save_intake_result(ticket_id, result, source_pdf_path=rel)
    except Exception as exc:  # noqa: BLE001
        failed = IntakeResult(
            status=STATUS_FAILED,
            metadata={},
            departments_needed=[],
            sections={},
            unmapped_topics=[],
            conflicts=[],
            intake_summary="",
            requires_ceo_approval=False,
            markdown_text="",
            readability_scores={},
            error_message=f"{type(exc).__name__}: {exc}",
        )
        pdf_path = store / _safe_filename(filename)
        try:
            rel = str(pdf_path.relative_to(REPO_ROOT)) if pdf_path.is_file() else ""
        except ValueError:
            rel = str(pdf_path) if pdf_path.is_file() else ""
        save_intake_result(ticket_id, failed, source_pdf_path=rel)


def _sync_mode() -> bool:
    return (os.getenv("RFP_INTAKE_SYNC") or "").strip().lower() in {"1", "true", "yes"}


@router.post("/tickets")
async def create_ticket(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
) -> dict[str, Any]:
    """Ticket-mode upload: returns quickly with status=analyzing; pipeline runs async."""
    original, raw = await read_document(file)

    ticket = create_analyzing_ticket(title=(title or "").strip() or None)
    # Persist PDF under data/raw/ before returning so analyzing tickets have artifacts.
    _persist_upload(ticket.ticket_id, raw, original)

    if _sync_mode():
        _run_pipeline_job(ticket.ticket_id, raw, original, title)
        saved = get_ticket(ticket.ticket_id)
        assert saved is not None
        payload = ticket_to_dict(saved)
        payload["terminal"] = saved.status in P1_TERMINAL
        return payload

    background_tasks.add_task(_run_pipeline_job, ticket.ticket_id, raw, original, title)
    return {
        "ticket_id": ticket.ticket_id,
        "status": STATUS_ANALYZING,
        "created_at": ticket.created_at,
        "terminal": False,
    }


@router.post("/upload")
async def upload_compat(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
) -> dict[str, Any]:
    """Backoffice alias for POST /rfp/tickets."""
    return await create_ticket(background_tasks, file=file, title=title)


@router.get("/tickets")
def list_rfp_tickets(limit: int = 50) -> dict[str, Any]:
    rows = [ticket_to_dict(t) for t in list_tickets(limit=limit)]
    return {"tickets": rows, "count": len(rows)}


@router.get("/part2/queue")
def part2_queue(limit: int = 50) -> dict[str, Any]:
    """DB-backed Part 2 queue (same API process — not a second service)."""
    from services.rfp.store import list_part2_queue

    items = list_part2_queue(limit=limit)
    return {"queue": items, "count": len(items)}


@router.get("/tickets/{ticket_id}/part2-handoff")
def get_part2_handoff(ticket_id: str) -> dict[str, Any]:
    """Return ticket_id + synthesizer work_streams for Part 2 (no PDF reparse)."""
    from services.rfp.store import load_part2_handoff

    try:
        return load_part2_handoff(ticket_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Ticket not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/tickets/{ticket_id}/generate-response")
def generate_response(ticket_id: str) -> dict[str, Any]:
    """Part 2: consume Part 1 ready handoff only (no PDF reparse / no parallel summary)."""
    from data.pipelines.rfp_response import Part1HandoffNotReady, run_response_for_ticket
    from services.rfp.store import save_response_result

    try:
        result = run_response_for_ticket(ticket_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Ticket not found") from exc
    except (ValueError, Part1HandoffNotReady) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    if result.error_message:
        raise HTTPException(status_code=409, detail=result.error_message)
    try:
        saved = save_response_result(ticket_id, result)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    payload = ticket_to_dict(saved)
    payload["part2_pipeline"] = result.to_dict()
    payload["part3_handoff"] = result.part3_handoff or payload.get("part3_handoff") or {}
    return payload


@router.post("/tickets/{ticket_id}/start-approval")
def start_approval(ticket_id: str) -> dict[str, Any]:
    """Part 3: pause for named-owner (and CEO if required) sign-off."""
    from data.pipelines.rfp_approval import Part2HandoffNotReady, run_approval_for_ticket

    try:
        result = run_approval_for_ticket(ticket_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Ticket not found") from exc
    except (ValueError, Part2HandoffNotReady) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    if result.error_message:
        raise HTTPException(status_code=409, detail=result.error_message)
    saved = get_ticket(ticket_id)
    if saved is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    payload = ticket_to_dict(saved)
    payload["part3_pipeline"] = result.to_dict()
    return payload


@router.post("/tickets/{ticket_id}/approvals")
def post_approval(
    ticket_id: str, body: dict[str, Any], user: dict = Depends(get_current_user)
) -> dict[str, Any]:
    """Record one CONTEXT owner (or CEO) decision on the same ticket."""
    from data.pipelines.rfp_approval.approvers import UnknownApproverError
    from services.rfp.store import record_approval_decision

    department_id = str(body.get("department_id") or "").strip()
    decision = str(body.get("decision") or body.get("approval_status") or "").strip()
    approver = str(body.get("approver") or "").strip()
    comment = body.get("comment")
    if not department_id or not decision or not approver:
        raise HTTPException(
            status_code=400,
            detail="department_id, decision, and approver are required",
        )
    signed_in_as = require_signer(department_id, user)
    try:
        return record_approval_decision(
            ticket_id,
            department_id=department_id,
            decision=decision,
            approver=approver,
            comment=str(comment) if comment is not None else None,
            signed_in_as=signed_in_as,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Ticket not found") from exc
    except UnknownApproverError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/tickets/{ticket_id}/sections/{department_id}/revision")
def post_revision(
    ticket_id: str,
    department_id: str,
    body: dict[str, Any],
    user: dict = Depends(get_current_user),
) -> dict[str, Any]:
    """Send a section back for sign-off after its approver asked for changes."""
    from services.rfp.store import submit_revision

    draft = str(body.get("draft_content") or "").strip()
    if not draft:
        raise HTTPException(status_code=400, detail="The revised section is empty.")
    signed_in_as = require_signer(department_id, user)
    try:
        return submit_revision(
            ticket_id,
            department_id=department_id,
            draft_content=draft,
            signed_in_as=signed_in_as,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Ticket not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/tickets/{ticket_id}/final-document")
def get_ticket_final_document(ticket_id: str) -> dict[str, Any]:
    """Return the FinalDocument only after completion (ticket status ``done``)."""
    from services.rfp.store import get_final_document

    ticket = get_ticket(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    if ticket.status != STATUS_DONE:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Final document is not available while ticket status is "
                f"{ticket.status!r} (requires status={STATUS_DONE!r})"
            ),
        )
    doc = get_final_document(ticket_id, require_done=True)
    if not doc:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Ticket status is {STATUS_DONE!r} but no FinalDocument is stored yet"
            ),
        )
    return doc


@router.get("/part3/queue")
def part3_queue(limit: int = 50) -> dict[str, Any]:
    from services.rfp.store import list_part3_queue

    items = list_part3_queue(limit=limit)
    return {"queue": items, "count": len(items)}


@router.get("/tickets/{ticket_id}")
def get_rfp_ticket(ticket_id: str) -> dict[str, Any]:
    ticket = get_ticket(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    # part1_terminal / pipeline_complete come from ticket_to_dict (all endpoints).
    return ticket_to_dict(ticket)