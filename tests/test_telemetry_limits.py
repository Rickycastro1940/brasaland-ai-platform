"""The open telemetry ingest route is bounded and does not block the event loop."""

from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

from api.app import app
import telemetry_limits
import telemetry_store


def _event(event_type: str = "section_viewed") -> dict:
    return {
        "eventID": "11111111-1111-4111-8111-111111111111",
        "timestamp": "2026-09-22T15:04:05Z",
        "sessionID": "02020202-0202-4202-8202-020202020202",
        "UserID": "7",
        "Event_type": event_type,
        "SchemaVersion": 1,
        "requestID": "01010101-0101-4101-8101-010101010101",
        "source": "uis.backoffice",
        "tags": {"source": "uis.backoffice", "location_scope": "none"},
        "properties": {
            "location_scope": "none",
            "app": "backoffice",
            "section": "login",
            "required": False,
            "ready": True,
            "path": "/login",
        },
    }


@pytest.fixture(autouse=True)
def stored(monkeypatch):
    telemetry_limits.clear_limits()
    calls: list[list] = []
    monkeypatch.setattr(telemetry_store, "insert_telemetry_rows", lambda rows: calls.append(rows))
    yield calls
    telemetry_limits.clear_limits()


def test_full_batch_is_stored_and_one_more_event_is_refused(stored):
    client = TestClient(app)
    limit = telemetry_limits.MAX_EVENTS
    assert client.post("/telemetry/events", json={"events": [_event()] * limit}).status_code == 200
    assert len(stored[0]) == limit
    assert client.post("/telemetry/events", json={"events": [_event()] * (limit + 1)}).status_code == 413
    assert len(stored) == 1


def test_oversized_body_is_refused(stored):
    body = b" " * (telemetry_limits.MAX_BODY_BYTES + 1)
    assert TestClient(app).post("/telemetry/events", content=body).status_code == 413
    assert stored == []


def test_rate_limit_is_per_caller_and_resets(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(telemetry_limits, "_clock", lambda: now[0])
    monkeypatch.setattr(telemetry_limits, "MAX_BATCHES_PER_WINDOW", 2)
    first = TestClient(app, client=("10.0.0.1", 1))
    other = TestClient(app, client=("10.0.0.2", 1))
    body = {"events": [_event()]}
    assert [first.post("/telemetry/events", json=body).status_code for _ in range(2)] == [200, 200]
    # A forged header does not buy a new allowance.
    refused = first.post("/telemetry/events", json=body, headers={"X-Forwarded-For": "1.2.3.4"})
    assert refused.status_code == 429
    assert refused.headers["Retry-After"] == "60"
    assert other.post("/telemetry/events", json=body).status_code == 200
    now[0] += telemetry_limits.WINDOW_SECONDS
    assert first.post("/telemetry/events", json=body).status_code == 200


def test_tracked_callers_are_bounded(monkeypatch):
    monkeypatch.setattr(telemetry_limits, "MAX_TRACKED_CLIENTS", 3)
    for last in range(6):
        TestClient(app, client=(f"10.0.1.{last}", 1)).post("/telemetry/events", json={"events": []})
    assert len(telemetry_limits._windows) == 3


def test_insert_runs_off_the_event_loop(monkeypatch):
    on_loop: list[bool] = []

    def insert(rows):
        try:
            asyncio.get_running_loop()
            on_loop.append(True)
        except RuntimeError:
            on_loop.append(False)

    monkeypatch.setattr(telemetry_store, "insert_telemetry_rows", insert)
    assert TestClient(app).post("/telemetry/events", json={"events": [_event()]}).status_code == 200
    assert on_loop == [False]
