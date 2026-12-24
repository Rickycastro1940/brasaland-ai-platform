"""Limits for the public ``POST /telemetry/events`` route.

The route stays open because sign-in events happen before a token exists and
``navigator.sendBeacon`` cannot send an Authorization header. These limits bound
what one caller can write. The staff app sends about 20 events per batch.

Counts live in this process. Several API processes each keep their own count.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict

from fastapi import HTTPException, Request

MAX_BODY_BYTES = 256 * 1024
MAX_EVENTS = 100
MAX_BATCHES_PER_WINDOW = 120
WINDOW_SECONDS = 60
MAX_TRACKED_CLIENTS = 10_000

_lock = threading.Lock()
_windows: OrderedDict[str, tuple[float, int]] = OrderedDict()


def _clock() -> float:
    return time.monotonic()


def clear_limits() -> None:
    """Forget every counted caller. Tests only."""
    with _lock:
        _windows.clear()


def check_rate(request: Request) -> None:
    """Count one batch for this caller, or raise 429.

    The key is the connection address. ``X-Forwarded-For`` is not read here
    because a caller can forge it. Behind a proxy, set uvicorn's
    ``FORWARDED_ALLOW_IPS`` so the address is the visitor's, not the proxy's.
    """
    key = request.client.host if request.client else "unknown"
    now = _clock()
    with _lock:
        started, count = _windows.get(key, (now, 0))
        if now - started >= WINDOW_SECONDS:
            started, count = now, 0
        if count >= MAX_BATCHES_PER_WINDOW:
            wait = max(1, int(WINDOW_SECONDS - (now - started)))
            raise HTTPException(
                status_code=429,
                detail="Too many telemetry batches. Try again shortly.",
                headers={"Retry-After": str(wait)},
            )
        _windows[key] = (started, count + 1)
        _windows.move_to_end(key)
        while len(_windows) > MAX_TRACKED_CLIENTS:
            _windows.popitem(last=False)


async def read_limited_body(request: Request) -> bytes:
    """Read the body, stopping with 413 as soon as it passes the limit."""
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > MAX_BODY_BYTES:
            raise HTTPException(status_code=413, detail="Telemetry batch is too large")
    return bytes(body)
