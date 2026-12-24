"""The intake reads the document it is given. None of these are the sample PDFs."""

from __future__ import annotations

import pytest

from data.pipelines.rfp_intake import classify_document

CITY = """REQUEST FOR PROPOSAL RFP 26-041
Client: City of Tamarac Parks and Recreation
Location: Tamarac, Florida
Service requested: Catering for the senior center lunch program, 180 meals per day.
Contract term: 24 months. Budget: not to exceed {budget}.
Vendors must carry $1,000,000 in general liability insurance.
Proposals due: January 30, 2027. Vendors must describe staffing and food safety.
"""


def test_city_catering_rfp_is_read_from_the_text() -> None:
    decision = classify_document(CITY.format(budget="$140,000 per year"))
    assert decision.is_valid_rfp
    assert decision.metadata["client_name"] == "City of Tamarac Parks and Recreation"
    assert decision.metadata["location"] == "Tamarac, Florida"
    assert decision.metadata["deadline"] == "2027-01-30"
    assert "180 meals" in decision.metadata["scope"]
    assert decision.metadata["estimated_contract_value_usd"] == 140_000


@pytest.mark.parametrize(
    ("budget", "needs_ceo"),
    [
        ("$140,000 per year", True),
        ("$140,000", True),
        ("USD 140k", True),
        ("$1.2 million", True),
        ("$5,000 per month", True),
        ("$40,000-$60,000", True),
        ("COP 400,000,000", True),
        ("COP $400.000.000 pesos", True),
        ("$50,000", False),
        ("$3,000 per month", False),
        ("COP 40,000,000", False),
        ("$18 per meal", False),
    ],
)
def test_ceo_sign_off_depends_on_the_amount_not_the_wording(budget: str, needs_ceo: bool) -> None:
    assert classify_document(CITY.format(budget=budget)).requires_ceo_approval is needs_ceo


def test_a_known_client_name_does_not_bring_canned_facts() -> None:
    decision = classify_document(
        "Client: Andes Tech Solutions\nLocation: Bogota\n"
        "Request for proposal: catering for 40 people at one single event.\n"
        "Budget: USD 900. Proposals due March 3, 2027."
    )
    assert decision.metadata["location"] == "Bogota"
    assert "40 people" in decision.metadata["scope"]
    assert decision.metadata["deadline"] == "2027-03-03"
    assert "220" not in str(decision.metadata)


def test_missing_facts_stay_empty() -> None:
    decision = classify_document("Client: Harbor Hall\nWe want catering for 60 guests. Proposals due May 4, 2027.")
    assert decision.metadata["budget_range"] is None
    assert decision.metadata["estimated_contract_value_usd"] is None
    assert decision.metadata["location"] is None


def test_a_date_without_a_year_is_not_given_one() -> None:
    decision = classify_document("Somos Grupo Sol, queremos catering para 90 personas en Cali. Lo necesitamos antes del 18 de agosto.")
    assert decision.metadata["client_name"] == "Grupo Sol"
    assert decision.metadata["location"] == "Cali"
    assert decision.metadata["deadline"] == "18 de agosto"


def test_work_brasaland_does_not_do_is_discarded() -> None:
    decision = classify_document(
        "REQUEST FOR PROPOSAL 26-077 AI chatbot for resident services\nClient: City of Miramar\n"
        "Budget: $90,000 per year. Proposals due February 10, 2027."
    )
    assert not decision.is_valid_rfp
    assert decision.discard_reason
