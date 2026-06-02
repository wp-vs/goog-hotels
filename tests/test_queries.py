from datetime import date

import pytest

from hotel_prices.queries import QueryParseError, row_to_query


def test_basic_row():
    q = row_to_query(
        {
            "Label": "Paris trip",
            "Query": "hotels in Paris",
            "Check-in": "2026-07-01",
            "Check-out": "2026-07-04",
            "Adults": "2",
            "Currency": "eur",
            "Provider": "serpapi",
        }
    )
    assert q.label == "Paris trip"
    assert q.query == "hotels in Paris"
    assert q.check_in == date(2026, 7, 1)
    assert q.check_out == date(2026, 7, 4)
    assert q.nights == 3
    assert q.currency == "EUR"  # upper-cased
    assert q.provider == "serpapi"


def test_header_aliases_and_defaults():
    q = row_to_query(
        {
            "city": "PAR",
            "check in date": "2026-07-01",
            "check out date": "2026-07-02",
        }
    )
    assert q.city_code == "PAR"
    assert q.adults == 2  # default
    assert q.currency == "USD"  # default
    assert q.provider == "all"  # default


@pytest.mark.parametrize("fmt", ["2026-07-01", "07/01/2026"])
def test_date_formats(fmt):
    q = row_to_query({"Query": "x", "Check-in": fmt, "Check-out": "2026-07-05"})
    assert q.check_in == date(2026, 7, 1)


def test_checkout_must_be_after_checkin():
    with pytest.raises(QueryParseError):
        row_to_query(
            {"Query": "x", "Check-in": "2026-07-05", "Check-out": "2026-07-01"}
        )


def test_requires_query_or_city():
    with pytest.raises(QueryParseError):
        row_to_query({"Check-in": "2026-07-01", "Check-out": "2026-07-02"})


def test_bad_provider():
    with pytest.raises(QueryParseError):
        row_to_query(
            {
                "Query": "x",
                "Check-in": "2026-07-01",
                "Check-out": "2026-07-02",
                "Provider": "bogus",
            }
        )
