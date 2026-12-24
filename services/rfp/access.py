"""Who may use the RFP routes, and who may sign off for each department.

``RFP_APPROVERS`` maps each department to one staff login::

    RFP_APPROVERS="marketing=camila@example.com,ceo=mariana@example.com"

A department that is not listed cannot be approved. ``RFP_DEMO_APPROVALS=1``
lifts that check so one person can walk through a demo. Never set it in production.
"""

from __future__ import annotations

import os

from fastapi import HTTPException, UploadFile

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_SUFFIXES = (".pdf", ".docx", ".md", ".txt")


def _flag(name: str) -> bool:
    return (os.getenv(name) or "").strip().lower() in {"1", "true", "yes"}


def approver_logins() -> dict[str, str]:
    pairs = (item.partition("=") for item in (os.getenv("RFP_APPROVERS") or "").split(","))
    return {dept.strip(): email.strip().casefold() for dept, sep, email in pairs if sep and email.strip()}


def require_signer(department_id: str, user: dict) -> str:
    """Return the signed-in email, or 403 when this login may not decide."""
    email = str(user.get("email") or "").strip().casefold()
    if _flag("RFP_DEMO_APPROVALS"):
        return email
    expected = approver_logins().get(department_id)
    if expected is None:
        raise HTTPException(status_code=403, detail="No approver login is set for this department.")
    if not email or email != expected:
        raise HTTPException(status_code=403, detail="Your login cannot approve for this department.")
    return email


async def read_document(file: UploadFile) -> tuple[str, bytes]:
    name = file.filename or "rfp.pdf"
    if not name.lower().endswith(ALLOWED_SUFFIXES):
        raise HTTPException(status_code=415, detail="Upload a PDF, Word, Markdown or text file.")
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="Empty file.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="The file is larger than 10 MB.")
    return name, raw
