"""Login, approver identity and upload limits on the real API."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.app import app
from services.reporting.auth_deps import get_current_user
from services.rfp import access

SEED = Path(__file__).resolve().parents[2] / "rfp-requests" / "brasaland" / "CONTEXT-brasaland-request-2.pdf"


@pytest.fixture()
def staff(tmp_path, monkeypatch) -> Iterator[TestClient]:
    from services.rfp.store import init_db, reset_engine

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'access.sqlite'}")
    monkeypatch.setenv("RFP_INTAKE_SYNC", "1")
    monkeypatch.delenv("RFP_DEMO_APPROVALS", raising=False)
    monkeypatch.delenv("RFP_APPROVERS", raising=False)
    reset_engine()
    init_db()
    app.dependency_overrides[get_current_user] = lambda: {"id": 7, "email": "camila@example.com"}
    yield TestClient(app)
    app.dependency_overrides.pop(get_current_user, None)
    reset_engine()


def test_every_rfp_route_needs_a_login() -> None:
    client = TestClient(app)
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        if path.startswith("/rfp"):
            for method in methods:
                assert client.request(method, path.replace("{ticket_id}", "x")).status_code == 401, (method, path)
                checked += 1
    assert checked >= 11


def _ready_ticket(client: TestClient) -> str:
    with SEED.open("rb") as handle:
        ticket_id = client.post("/rfp/tickets", files={"file": (SEED.name, handle, "application/pdf")}).json()["ticket_id"]
    assert client.post(f"/rfp/tickets/{ticket_id}/generate-response").status_code == 200
    assert client.post(f"/rfp/tickets/{ticket_id}/start-approval").status_code == 200
    return ticket_id


def test_typing_an_approver_name_is_not_enough(staff: TestClient, monkeypatch) -> None:
    ticket_id = _ready_ticket(staff)
    url = f"/rfp/tickets/{ticket_id}/approvals"
    marketing = {"department_id": "marketing", "decision": "approved", "approver": "Camila Ospina"}
    procurement = {"department_id": "procurement", "decision": "approved", "approver": "Lucía Fernández"}
    assert staff.post(url, json=marketing).status_code == 403

    monkeypatch.setenv("RFP_APPROVERS", "marketing=camila@example.com, procurement=lucia@example.com")
    assert staff.post(url, json=procurement).status_code == 403
    approved = staff.post(url, json=marketing)
    assert approved.status_code == 200, approved.text
    log = approved.json()["metadata"]["decision_log"]
    assert [(row["department_id"], row["signed_in_as"]) for row in log] == [("marketing", "camila@example.com")]


def test_upload_limits(staff: TestClient, monkeypatch) -> None:
    post = lambda name, body: staff.post("/rfp/tickets", files={"file": (name, body)}).status_code  # noqa: E731
    assert post("run.exe", b"x" * 100) == 415
    assert post("empty.pdf", b"") == 400
    monkeypatch.setattr(access, "MAX_UPLOAD_BYTES", 50)
    assert post("big.txt", b"x" * 51) == 413


def _decide(client: TestClient, ticket_id: str, department: str, decision: str):
    names = {"marketing": "Camila Ospina", "operaciones": "Felipe Guerrero", "procurement": "Lucía Fernández",
             "training": "Jake Morrison", "ceo": "Mariana Restrepo"}
    body = {"department_id": department, "decision": decision, "approver": names[department], "comment": "Lower the price"}
    return client.post(f"/rfp/tickets/{ticket_id}/approvals", json=body)


def test_a_revised_section_goes_back_for_approval_and_can_finish(staff: TestClient, monkeypatch) -> None:
    monkeypatch.setenv("RFP_DEMO_APPROVALS", "1")
    ticket_id = _ready_ticket(staff)
    url = f"/rfp/tickets/{ticket_id}"
    departments = [row["department_id"] for row in staff.get(url).json()["department_sections"]]
    first, *others = departments
    revise = f"{url}/sections/{first}/revision"

    assert staff.post(revise, json={"draft_content": "Early edit"}).status_code == 409
    assert _decide(staff, ticket_id, others[0], "approved").status_code == 200
    assert _decide(staff, ticket_id, first, "request_changes").status_code == 200
    assert _decide(staff, ticket_id, first, "approved").status_code == 409
    assert staff.post(revise, json={"draft_content": "   "}).status_code == 400

    revised = staff.post(revise, json={"draft_content": "Revised price per cover"})
    assert revised.status_code == 200, revised.text
    rows = {row["department_id"]: row for row in revised.json()["department_sections"]}
    assert rows[first]["approval_status"] == "pending"
    assert rows[first]["draft_content"] == "Revised price per cover"
    assert rows[first]["evaluation_results"]["draft_writer"] == {"mode": "staff"}
    assert rows[others[0]]["evaluation_results"]["draft_writer"]["mode"] == "template"
    assert rows[others[0]]["approval_status"] == "approved"

    for department in [first, *others[1:]]:
        assert _decide(staff, ticket_id, department, "approved").status_code == 200
    ticket = staff.get(url).json()
    if ticket["requires_ceo_approval"]:
        assert _decide(staff, ticket_id, "ceo", "approved").status_code == 200
    assert staff.get(url).json()["status"] == "done"
    assert "Revised price per cover" in str(staff.get(f"{url}/final-document").json())


def test_a_revision_needs_the_department_login_and_resets_the_ceo(staff: TestClient, monkeypatch) -> None:
    from services.rfp.store import load_part3_ticket_state

    monkeypatch.setenv("RFP_DEMO_APPROVALS", "1")
    body = b"RFP\nClient: City of Tamarac\nLocation: Tamarac, Florida\nCatering for 180 meals per day.\n" \
           b"Budget: $140,000 per year.\nProposals due: January 30, 2027.\n"
    ticket_id = staff.post("/rfp/tickets", files={"file": ("city.txt", body, "text/plain")}).json()["ticket_id"]
    url = f"/rfp/tickets/{ticket_id}"
    assert staff.post(f"{url}/generate-response").status_code == 200
    assert staff.post(f"{url}/start-approval").status_code == 200
    first, *others = [row["department_id"] for row in staff.get(url).json()["department_sections"]]
    _decide(staff, ticket_id, first, "request_changes")
    for department in [*others, "ceo"]:
        assert _decide(staff, ticket_id, department, "approved").status_code == 200

    monkeypatch.delenv("RFP_DEMO_APPROVALS")
    revise = f"{url}/sections/{first}/revision"
    assert staff.post(revise, json={"draft_content": "New"}).status_code == 403
    monkeypatch.setenv("RFP_DEMO_APPROVALS", "1")
    assert staff.post(revise, json={"draft_content": "New"}).status_code == 200
    assert not load_part3_ticket_state(ticket_id)["ceo_approval"].get("approval_status") == "approved"
    assert _decide(staff, ticket_id, first, "approved").status_code == 200
    assert staff.get(url).json()["status"] != "done"
    assert _decide(staff, ticket_id, "ceo", "approved").status_code == 200
    assert staff.get(url).json()["status"] == "done"


def test_changes_asked_by_the_ceo_can_be_made(staff: TestClient, monkeypatch) -> None:
    monkeypatch.setenv("RFP_DEMO_APPROVALS", "1")
    body = b"RFP\nClient: City of Tamarac\nLocation: Tamarac, Florida\nCatering for 180 meals per day.\n" \
           b"Budget: $140,000 per year.\nProposals due: January 30, 2027.\n"
    ticket_id = staff.post("/rfp/tickets", files={"file": ("city.txt", body, "text/plain")}).json()["ticket_id"]
    url = f"/rfp/tickets/{ticket_id}"
    staff.post(f"{url}/generate-response")
    staff.post(f"{url}/start-approval")
    departments = [row["department_id"] for row in staff.get(url).json()["department_sections"]]
    for department in departments:
        assert _decide(staff, ticket_id, department, "approved").status_code == 200
    assert _decide(staff, ticket_id, "ceo", "request_changes").status_code == 200
    revise = f"{url}/sections/{departments[0]}/revision"
    assert staff.post(revise, json={"draft_content": "New for the CEO"}).status_code == 200
    assert _decide(staff, ticket_id, departments[0], "approved").status_code == 200
    assert _decide(staff, ticket_id, "ceo", "approved").status_code == 200
    assert staff.get(url).json()["status"] == "done"
