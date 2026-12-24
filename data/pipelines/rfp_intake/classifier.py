"""Classifier — first step after markdown conversion. Rules only, no model call.

CONTEXT-rfp.md Milestone 9 (§2.1–§2.2, §4):
- Accept formal RFPs and informal letters of intent that are Brasaland B2B
  opportunities (catering, concession, co-branding).
- Reject franchise / non-RFP inquiries (seed #3) with an explicit discard reason.
- Route only CONTEXT department ids: marketing, operaciones, procurement, training.
- Do not invent volumes; department choice follows document content.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from data.pipelines.rfp_intake.constants import (
    CEO_USD_THRESHOLD,
    DISCARD_EMPTY_DOCUMENT,
    DISCARD_MISSING_CORE_FIELDS,
    DISCARD_NOT_AN_RFP,
    MIN_MARKDOWN_CHARS,
    RFP_METADATA_FIELDS,
    STATUS_DISCARDED,
)
from data.pipelines.rfp_intake.context_rules import (
    CONTEXT_REJECT_SIGNALS,
    CONTEXT_RFP_ACCEPT_SIGNALS,
    select_departments_from_content,
)
from data.pipelines.rfp_intake.extract import contract_money, exceeds_usd, extract_metadata

logger = logging.getLogger(__name__)


@dataclass
class ClassifierDecision:
    """Outcome of the classifier agent (first gate after convert)."""

    is_valid_rfp: bool
    metadata: dict[str, Any] = field(default_factory=dict)
    departments_needed: list[str] = field(default_factory=list)
    unmapped_topics: list[str] = field(default_factory=list)
    requires_ceo_approval: bool = False
    discard_reason: str | None = None
    discard_rule_id: str | None = None
    rationale: str = ""

    @property
    def status(self) -> str:
        """Ticket status contribution: discarded or continue (not terminal yet)."""
        return STATUS_DISCARDED if not self.is_valid_rfp else "accepted"


def _empty_rfp_metadata() -> dict[str, Any]:
    """CONTEXT §2.3 RFP metadata skeleton."""
    return {field: None for field in RFP_METADATA_FIELDS if field != "departments_needed"} | {
        "estimated_contract_value_usd": None,
    }


def _count_missing_core_fields(metadata: dict[str, Any]) -> list[str]:
    """CONTEXT §2.2 core: client, service/scope, deadline (budget optional)."""
    missing: list[str] = []
    if not (metadata.get("client_name") or "").strip():
        missing.append("client_name")
    if not (metadata.get("scope") or metadata.get("service_type") or "").strip():
        missing.append("scope")
    if not (metadata.get("deadline") or "").strip():
        missing.append("deadline")
    return missing


def _has_rfp_service_signal(text_cf: str) -> bool:
    return any(token in text_cf for token in CONTEXT_RFP_ACCEPT_SIGNALS)


def _has_franchise_signal(text_cf: str) -> bool:
    return any(token in text_cf for token in CONTEXT_REJECT_SIGNALS)


def _discard(
    *,
    reason: str,
    rule_id: str,
    metadata: dict[str, Any] | None = None,
    rationale: str = "",
) -> ClassifierDecision:
    """Build a discard decision — reason is mandatory (no silent rejects)."""
    reason = (reason or "").strip()
    rule_id = (rule_id or "").strip()
    if not reason or not rule_id:
        raise ValueError(
            "Classifier discard requires discard_reason and discard_rule_id "
            "(refusing silent failure)."
        )
    decision = ClassifierDecision(
        is_valid_rfp=False,
        metadata=dict(metadata or {}),
        departments_needed=[],
        discard_reason=reason,
        discard_rule_id=rule_id,
        rationale=rationale or reason,
    )
    logger.warning(
        "classifier_agent discarded document rule=%s reason=%s",
        rule_id,
        reason,
    )
    return decision


def classifier_agent(markdown_text: str) -> ClassifierDecision:
    """First intake agent: CONTEXT-aligned valid-RFP gate.

    Returns an accept decision (continue to department workers) or a discard
    decision that must stop the flow with ``status=discarded``.
    """
    text = (markdown_text or "").strip()
    if len(text) < MIN_MARKDOWN_CHARS:
        return _discard(
            reason=(
                "Converted markdown is empty or too short to classify as a "
                "Brasaland RFP (CONTEXT §2.2)."
            ),
            rule_id=DISCARD_EMPTY_DOCUMENT,
            rationale="convert produced insufficient text for classification",
        )

    text_cf = text.casefold()

    # CONTEXT §4 seed #3 — franchise inquiry with no scope/budget/deadline
    if _has_franchise_signal(text_cf) and not _has_rfp_service_signal(text_cf):
        return _discard(
            reason=(
                "Franchise inquiry with no corporate scope, budget, or proposal "
                "deadline; not a Brasaland B2B RFP (CONTEXT §4 seed #3)."
            ),
            rule_id=DISCARD_NOT_AN_RFP,
            rationale="CONTEXT reject: franchise without catering/concession/RFP markers",
        )

    # CONTEXT §2.2 — must look like catering / concession / co-branding RFP
    # (formal PDF or informal letter of intent)
    if not _has_rfp_service_signal(text_cf):
        return _discard(
            reason=(
                "Document is not a Brasaland corporate RFP under CONTEXT §2.2 "
                "(expected catering, concession, or co-branding opportunity)."
            ),
            rule_id=DISCARD_NOT_AN_RFP,
            rationale="missing CONTEXT RFP accept signals",
        )

    metadata = _empty_rfp_metadata() | extract_metadata(text)
    needs_ceo = exceeds_usd(contract_money(text), CEO_USD_THRESHOLD)
    missing = _count_missing_core_fields(metadata)
    if len(missing) >= 2:
        return _discard(
            reason=(
                "Missing required Brasaland RFP fields from CONTEXT §2.2 "
                f"({', '.join(missing)}); need client, scope/service, and deadline."
            ),
            rule_id=DISCARD_MISSING_CORE_FIELDS,
            metadata=metadata,
            rationale=f"missing_core_fields={missing}",
        )

    depts = select_departments_from_content(
        text_cf, service_type=metadata.get("service_type")
    )
    decision = ClassifierDecision(
        is_valid_rfp=True,
        metadata=metadata,
        departments_needed=depts,
        requires_ceo_approval=needs_ceo,
        rationale=(
            "Accepted as Brasaland B2B RFP (CONTEXT §2.2); "
            f"departments={depts}."
        ),
    )
    logger.info("classifier_agent accepted: %s", decision.rationale)
    return decision


def assert_no_silent_discard(decision: ClassifierDecision) -> None:
    """Guard used by the pipeline — discarded without reason is a hard error."""
    if decision.is_valid_rfp:
        return
    if not (decision.discard_reason or "").strip():
        raise RuntimeError(
            "Classifier discarded without discard_reason (silent failure forbidden)."
        )
    if not (decision.discard_rule_id or "").strip():
        raise RuntimeError(
            "Classifier discarded without discard_rule_id (silent failure forbidden)."
        )


def classify_document(markdown_text: str) -> ClassifierDecision:
    return classifier_agent(markdown_text)
