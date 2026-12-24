"""Persist Brasaland telemetry batches.

``POST /telemetry/events`` accepts ``{"events": [...]}``. Each item is validated
on its own with ``TelemetryEvent.model_validate``. Valid rows are inserted in
one bulk request. Invalid items increment ``rejected`` and do not cancel the
batch. The envelope itself must still be a JSON object with an ``events`` array.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ValidationError

from config import TELEMETRY_ENDPOINT
import telemetry_store
from telemetry_limits import MAX_EVENTS, check_rate, read_limited_body
from telemetry_schemas import TelemetryEvent
from users import get_current_user
from services.telemetry.analysis import (
    TelemetryNotConfigured,
    TelemetryUnavailable,
    supabase_configured,
)
from services.telemetry.report import InvalidPeriod, get_cached_report, resolve_period

logger = logging.getLogger("brasaland.telemetry")
logger.setLevel(logging.INFO)

router = APIRouter(tags=["telemetry"])


class TelemetryIngestResponse(BaseModel):
    received: int
    stored: int
    rejected: int


def _parse_envelope(raw: bytes) -> list[Any]:
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=422, detail="Telemetry batch must be JSON") from error
    if not isinstance(payload, dict) or not isinstance(payload.get("events"), list):
        raise HTTPException(
            status_code=422,
            detail="Telemetry batch must be a JSON object with an events array",
        )
    return payload["events"]


@router.post("/telemetry/events", response_model=TelemetryIngestResponse)
async def ingest_telemetry_events(request: Request) -> TelemetryIngestResponse:
    """Validate each raw event, bulk-insert the valid ones, and count the rest.

    The body is parsed as JSON regardless of content type so ``navigator.sendBeacon``
    (text/plain) and ``fetch`` (application/json) both work. ``events`` is not
    typed as ``list[TelemetryEvent]``: one invalid item must not 422 the batch.
    No login is required, so ``telemetry_limits`` caps batch size and rate.
    """
    check_rate(request)
    events = _parse_envelope(await read_limited_body(request))
    if len(events) > MAX_EVENTS:
        raise HTTPException(status_code=413, detail=f"Telemetry batch is limited to {MAX_EVENTS} events")
    valid: list[TelemetryEvent] = []
    rejected = 0
    for raw in events:
        if not telemetry_store.is_storable(raw):
            rejected += 1
            continue
        try:
            valid.append(TelemetryEvent.model_validate(raw))
        except ValidationError:
            rejected += 1

    received = len(events)
    if valid:
        rows = [telemetry_store.event_to_row(event) for event in valid]
        # The insert is a blocking HTTP call. On the event loop it would stall chat and alerts.
        await run_in_threadpool(telemetry_store.insert_telemetry_rows, rows)
    stored = len(valid)

    logger.info(
        "Telemetry received %s event(s) stored=%s rejected=%s via %s",
        received,
        stored,
        rejected,
        TELEMETRY_ENDPOINT,
    )
    for event in valid:
        logger.info("telemetry event_type=%s", event.Event_type)
    return TelemetryIngestResponse(received=received, stored=stored, rejected=rejected)


@router.get("/telemetry/report")
def read_telemetry_report(
    start_date: str | None = None,
    end_date: str | None = None,
    _user: dict = Depends(get_current_user),
) -> dict:
    """Serve the cached technical report for one UTC window.

    ``start_date`` and ``end_date`` are optional ISO 8601 instants. When both
    are omitted, the window is the last 7 days (UTC), resolved once and passed
    to every metric. The same pair is served from memory for 60 seconds.
    Staff Bearer JWT required, same as the other internal routes.
    """
    try:
        start, end = resolve_period(start_date, end_date)
    except InvalidPeriod as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if not supabase_configured():
        raise HTTPException(status_code=503, detail="Telemetry storage is not configured")
    try:
        return get_cached_report(start, end)
    except TelemetryNotConfigured as error:
        raise HTTPException(status_code=503, detail="Telemetry storage is not configured") from error
    except TelemetryUnavailable as error:
        raise HTTPException(status_code=503, detail="Telemetry storage is unavailable") from error
