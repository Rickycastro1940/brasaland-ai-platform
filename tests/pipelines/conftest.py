"""Signed-in staff for the RFP pipeline tests. Access control has its own tests."""

from __future__ import annotations

import pytest
from fastapi import FastAPI

from services.reporting.auth_deps import get_current_user


@pytest.fixture(autouse=True)
def _signed_in_rfp_staff(request, monkeypatch):
    if "test_rfp" not in request.node.nodeid or "test_rfp_access" in request.node.nodeid:
        return
    monkeypatch.setenv("RFP_DEMO_APPROVALS", "1")
    original = FastAPI.__init__

    def signed_in(self, *args, **kwargs):
        original(self, *args, **kwargs)
        self.dependency_overrides[get_current_user] = lambda: {"id": 1, "email": "staff@example.com"}

    monkeypatch.setattr(FastAPI, "__init__", signed_in)
