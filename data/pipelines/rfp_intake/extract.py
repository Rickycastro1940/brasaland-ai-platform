"""Read RFP facts from the document text with rules. No model is called.

Every value comes from the text. A fact that is not stated stays ``None`` so it
is reported as an open question. Nothing here depends on a particular client.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, NamedTuple

# Same illustrative rate as services/api/domain_facts.py. Used only to decide
# whether a COP contract needs CEO sign-off, never to state a USD price.
ILLUSTRATIVE_USD_COP = 4000

_UPPER = "A-ZÁÉÍÓÚÑ"
_PLACE_WORD = rf"(?:(?:St|Ft|Mt)\.|[{_UPPER}][\w'’-]+)"
_PLACE = rf"{_PLACE_WORD}(?:(?: |, )(?:de |del )?{_PLACE_WORD}){{0,3}}"

_CLIENT_LABEL = re.compile(
    r"^\W*(?:issuing organi[sz]ation|organi[sz]ation|client(?: name)?|issuing agency|agency|"
    r"company|cliente|empresa|organizaci[oó]n)\s*:\s*(.+)$",
    re.I | re.M,
)
_CLIENT_INTRO = re.compile(rf"\b(?:somos|we are|nosotros somos)\s+((?:[{_UPPER}][\w&.'’-]*\s?)+)", re.I)
_LOCATION_LABEL = re.compile(
    r"(?:^|[.;]\s+)\W*(?:service location|location|place of performance|ubicaci[oó]n|lugar|ciudad)\s*:\s*([^\n.;]+)",
    re.I | re.M,
)
_LOCATION_SITE = re.compile(
    rf"\b(?i:offices?|properties|resorts?|locations?|sites?|venue|campus|event|oficinas?|evento|planta)\s+"
    rf"(?i:in|en|at)\s+({_PLACE})"
)
_LOCATION_ANY = re.compile(rf"\b(?i:in|en)\s+({_PLACE})")
_SCOPE_LABEL = re.compile(
    r"(?:^|[.;]\s+)\W*(?:services? requested|scope(?: of work)?|services?|alcance|servicio)\s*:\s*([^\n]+)",
    re.I | re.M,
)
_SCOPE_HEADING = re.compile(r"^\W*(?:\d+\.\s*)?(?:scope of work|services requested|alcance)\b[^\n:]*$", re.I | re.M)
_NEXT_HEADING = re.compile(r"^\s*\d+\.\s+\S", re.M)
_VOLUME = re.compile(
    r"\d[\d.,]*\s*(?:people|persons|employees|guests|diners|attendees|meals|covers|personas|empleados|comensales|almuerzos)",
    re.I,
)
_DEADLINE = re.compile(
    r"(?:proposals? due(?: date)?(?: by)?|due date|submission deadline|response deadline|deadline|closing date|"
    r"fecha l[ií]mite|antes del?)\s*:?\s*(?:is\s+|by\s+|on\s+)?([^\n]+)",
    re.I,
)
_MONTHS = {
    name: index
    for index, names in enumerate(
        (
            ("january", "jan", "enero"), ("february", "feb", "febrero"), ("march", "mar", "marzo"),
            ("april", "apr", "abril"), ("may", "mayo"), ("june", "jun", "junio"), ("july", "jul", "julio"),
            ("august", "aug", "agosto"), ("september", "sept", "sep", "septiembre"),
            ("october", "oct", "octubre"), ("november", "nov", "noviembre"), ("december", "dec", "diciembre"),
        ),
        start=1,
    )
    for name in names
}
_MONTH = "|".join(sorted(_MONTHS, key=len, reverse=True))
_DATE_ISO = re.compile(r"\d{4}-\d{2}-\d{2}")
_DATE_US = re.compile(rf"\b({_MONTH})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+(\d{{4}}))?", re.I)
_DATE_ES = re.compile(rf"\b(\d{{1,2}})\s+(?:de\s+)?({_MONTH})\b\.?(?:\s+(?:de\s+)?(\d{{4}}))?", re.I)

_NUMBER = r"\d[\d.,]*\d|\d"
_MONEY = re.compile(
    rf"(?P<pre>USD|US\$|COP|\$)\s*\$?\s*(?P<a>{_NUMBER})\s*(?P<ak>k\b|m\b|million|millones)?"
    rf"(?:\s*(?:[-–—]|to|a)\s*(?:USD|US\$|COP|\$)?\s*\$?\s*(?P<b>{_NUMBER})\s*(?P<bk>k\b|m\b|million|millones)?)?"
    rf"\s*(?P<post>USD|COP|pesos|d[oó]lares|dollars)?",
    re.I,
)
_VALUE_CONTEXT = re.compile(r"budget|contract value|annual|not to exceed|estimated|per year|/\s*year|presupuesto|valor", re.I)
_NOT_VALUE = re.compile(r"insurance|liability|bond|penalt|fine\b|revenue|seguro|p[oó]liza|multa", re.I)
_PER_UNIT = re.compile(r"^\W*(?:usd|cop)?\W*(?:per|a|each|por|/)\s*(?:person|people|meal|plate|cover|guest|event|persona|plato|cubierto|comensal|evento)", re.I)
_PER_MONTH = re.compile(r"^\W*(?:usd|cop)?\W*(?:(?:per|a|each|por|al|/)\s*(?:month|mes)|monthly|mensual)", re.I)
_PER_WEEK = re.compile(r"^\W*(?:usd|cop)?\W*(?:(?:per|a|each|por|/)\s*(?:week|semana)|weekly|semanal)", re.I)


class Money(NamedTuple):
    text: str
    annual_upper: float
    currency: str


def _clean(value: str, limit: int = 160) -> str:
    return " ".join(value.split()).strip(" .,;:—–-")[:limit].strip()


def _sentences(text: str) -> list[str]:
    flat = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
    return [part.strip() for part in re.split(r"\n+|(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡$])", flat) if part.strip()]


def client_name(text: str) -> str | None:
    labelled = _CLIENT_LABEL.search(text)
    if labelled:
        # A one-line document can run on: "City of Miramar. Location: ..."
        return _clean(re.split(r"\.\s+(?=[A-Z][\w ]{2,30}:)", labelled.group(1))[0], 120) or None
    intro = _CLIENT_INTRO.search(text)
    return _clean(intro.group(1), 120) if intro and intro.group(1).strip()[:1].isupper() else None


def location(text: str) -> str | None:
    for pattern in (_LOCATION_LABEL, _LOCATION_SITE, _LOCATION_ANY):
        for match in pattern.finditer(text):
            value = _clean(match.group(1), 80)
            if value and value.split()[0].casefold().rstrip(".,") not in _MONTHS:
                return value
    return None


def scope(text: str) -> str | None:
    heading = _SCOPE_HEADING.search(text)
    if heading:
        body = text[heading.end():]
        stop = _NEXT_HEADING.search(body)
        items = _clean(re.sub(r"\(cid:\d+\)|[•*]", ";", body[: stop.start()] if stop else body[:900]), 600)
        items = re.sub(r"\s*;\s*", "; ", items).strip("; ")
        if items:
            return items
    labelled = _SCOPE_LABEL.search(text)
    if labelled:
        return _clean(labelled.group(1), 400) or None
    volume = [sentence for sentence in _sentences(text) if _VOLUME.search(sentence)]
    return _clean(" ".join(volume[:2]), 400) if volume else None


def _iso(year: str | None, month: str, day: str) -> str | None:
    if not year:
        return None
    try:
        return date(int(year), _MONTHS[month.casefold()], int(day)).isoformat()
    except ValueError:
        return None


def deadline(text: str) -> str | None:
    """ISO date when the document gives a year. Otherwise the words as written."""
    flat = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
    for match in _DEADLINE.finditer(flat):
        value = match.group(1)[:120]
        iso = _DATE_ISO.search(value)
        if iso:
            return iso.group(0)
        us, es = _DATE_US.search(value), _DATE_ES.search(value)
        if us:
            return _iso(us.group(3), us.group(1), us.group(2)) or _clean(us.group(0))
        if es:
            return _iso(es.group(3), es.group(2), es.group(1)) or _clean(es.group(0))
    iso = _DATE_ISO.search(flat)
    return iso.group(0) if iso else None


def _amount(raw: str, suffix: str | None) -> float:
    digits = raw.strip(".,")
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", digits):
        number = float(re.sub(r"[.,]", "", digits))
    else:
        number = float(re.sub(r",(?=\d{3}\b)", "", digits).replace(",", "."))
    unit = (suffix or "").casefold()
    return number * (1_000 if unit == "k" else 1_000_000 if unit else 1)


def contract_money(text: str) -> Money | None:
    """The contract budget, as a yearly upper bound in the currency written.

    Unit prices and insurance limits are skipped. A bare ``$`` counts as USD.
    """
    found: list[tuple[bool, Money]] = []
    for sentence in _sentences(text):
        if _NOT_VALUE.search(sentence):
            continue
        for match in _MONEY.finditer(sentence):
            tail = sentence[match.end():]
            if _PER_UNIT.search(tail):
                continue
            try:
                low = _amount(match["a"], match["ak"] or match["bk"])
                high = _amount(match["b"], match["bk"]) if match["b"] else low
            except ValueError:
                continue
            words = f"{match['pre']} {match['post'] or ''}".casefold()
            cop = "cop" in words or "pesos" in words
            factor = 12 if _PER_MONTH.search(tail) else 52 if _PER_WEEK.search(tail) else 1
            money = Money(_clean(match.group(0)), max(low, high) * factor, "COP" if cop else "USD")
            found.append((bool(_VALUE_CONTEXT.search(sentence)), money))
    if not found:
        return None
    named = [money for in_context, money in found if in_context]
    return max(named or [money for _, money in found], key=lambda m: m.annual_upper / (ILLUSTRATIVE_USD_COP if m.currency == "COP" else 1))


def exceeds_usd(money: Money | None, threshold: float) -> bool:
    if money is None:
        return False
    rate = ILLUSTRATIVE_USD_COP if money.currency == "COP" else 1
    return money.annual_upper / rate > threshold


def extract_metadata(text: str) -> dict[str, Any]:
    text_cf = text.casefold()
    kinds = []
    if "co-brand" in text_cf:
        kinds.append("co-branding")
    if "concession" in text_cf or "concesión" in text_cf:
        kinds.append("concession")
    if "catering" in text_cf:
        kinds.append("catering")
    money = contract_money(text)
    return {
        "client_name": client_name(text),
        "location": location(text),
        "service_type": " and ".join(kinds) or None,
        "scope": scope(text),
        "deadline": deadline(text),
        "budget_range": money.text if money else None,
        "estimated_contract_value_usd": money.annual_upper if money and money.currency == "USD" else None,
    }
