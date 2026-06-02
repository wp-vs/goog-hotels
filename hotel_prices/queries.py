"""Parse spreadsheet ``Queries`` rows into :class:`HotelQuery` objects.

The ``Queries`` tab is a simple table with a header row. Recognized columns
(case-insensitive, spaces/underscores ignored):

    Label        free-text grouping label (optional)
    Query        location or hotel name for SerpApi (required for serpapi)
    City code    IATA city code for Amadeus, e.g. PAR (required for amadeus)
    Check-in     YYYY-MM-DD
    Check-out    YYYY-MM-DD
    Adults       integer, default 2
    Children     integer, default 0
    Currency     ISO code, default USD
    Provider     serpapi | amadeus | all (default all)

Parsing is intentionally forgiving: blank rows are skipped and per-row errors
are collected rather than raised, so one bad row doesn't sink the batch.
"""

from __future__ import annotations

from datetime import date, datetime

from .models import HotelQuery


class QueryParseError(ValueError):
    """A single ``Queries`` row could not be parsed."""


# Canonical column order written by ``bootstrap``. Each header normalizes onto
# an entry in ``_COLUMN_ALIASES`` below, so a bootstrapped sheet parses cleanly.
QUERY_HEADERS: list[str] = [
    "Label",
    "Query",
    "City code",
    "Check-in",
    "Check-out",
    "Adults",
    "Children",
    "Currency",
    "Provider",
]


def sample_query_rows() -> list[list[str]]:
    """Illustrative rows for a freshly bootstrapped ``Queries`` tab.

    Rows align to :data:`QUERY_HEADERS`. One shows an ``all``-provider search
    with both a free-text query (SerpApi) and a city code (Amadeus); the other
    a SerpApi-only search. Users edit these in the sheet.
    """
    return [
        ["Paris July", "hotels in Paris", "PAR", "2026-07-01", "2026-07-04",
         "2", "0", "EUR", "all"],
        ["NYC trip", "Times Square hotels", "NYC", "2026-08-10", "2026-08-12",
         "2", "1", "USD", "serpapi"],
    ]


def _norm(key: str) -> str:
    return key.strip().lower().replace(" ", "").replace("_", "").replace("-", "")


# Map normalized header variants -> canonical field name.
_COLUMN_ALIASES = {
    "label": "label",
    "name": "label",
    "query": "query",
    "search": "query",
    "location": "query",
    "hotel": "query",
    "citycode": "city_code",
    "city": "city_code",
    "checkin": "check_in",
    "checkindate": "check_in",
    "checkout": "check_out",
    "checkoutdate": "check_out",
    "adults": "adults",
    "children": "children",
    "kids": "children",
    "currency": "currency",
    "provider": "provider",
}


def _parse_date(value: str, field: str) -> date:
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise QueryParseError(f"{field!r} is not a valid date: {value!r}")


def _parse_int(value: str, field: str, default: int) -> int:
    value = value.strip()
    if not value:
        return default
    try:
        return int(float(value))
    except ValueError:
        raise QueryParseError(f"{field!r} must be a whole number: {value!r}")


def row_to_query(raw: dict[str, str]) -> HotelQuery:
    """Convert one header->value mapping into a :class:`HotelQuery`."""
    fields: dict[str, str] = {}
    for key, value in raw.items():
        canonical = _COLUMN_ALIASES.get(_norm(key))
        if canonical:
            fields[canonical] = (value or "").strip()

    if "check_in" not in fields or not fields["check_in"]:
        raise QueryParseError("missing Check-in date")
    if "check_out" not in fields or not fields["check_out"]:
        raise QueryParseError("missing Check-out date")

    check_in = _parse_date(fields["check_in"], "Check-in")
    check_out = _parse_date(fields["check_out"], "Check-out")
    if check_out <= check_in:
        raise QueryParseError("Check-out must be after Check-in")

    provider = (fields.get("provider") or "all").lower()
    if provider not in {"all", "serpapi", "amadeus"}:
        raise QueryParseError(f"unknown provider: {provider!r}")

    query_text = fields.get("query", "")
    city_code = (fields.get("city_code") or "").upper() or None
    if not query_text and not city_code:
        raise QueryParseError("row needs a Query and/or a City code")

    return HotelQuery(
        query=query_text,
        check_in=check_in,
        check_out=check_out,
        adults=_parse_int(fields.get("adults", ""), "Adults", 2),
        children=_parse_int(fields.get("children", ""), "Children", 0),
        currency=(fields.get("currency") or "USD").upper(),
        city_code=city_code,
        provider=provider,
        label=fields.get("label", ""),
    )
