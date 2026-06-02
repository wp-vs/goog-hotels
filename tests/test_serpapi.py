from datetime import date

import pytest

from hotel_prices.models import HotelQuery
from hotel_prices.providers.base import ProviderError
from hotel_prices.providers.serpapi import SerpApiProvider
from tests.conftest import FakeResponse, FakeSession


def make_query():
    return HotelQuery(
        query="hotels in Paris",
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 4),
        currency="EUR",
        label="Paris",
    )


def test_parses_properties():
    payload = {
        "properties": [
            {
                "name": "Hotel Lumiere",
                "total_rate": {"lowest": "€360", "extracted_lowest": 360},
                "rate_per_night": {"lowest": "€120", "extracted_lowest": 120},
                "overall_rating": 4.5,
                "address": "1 Rue de Rivoli",
                "link": "https://example.com/lumiere",
            },
            {
                # Only per-night present -> total should be derived (x3 nights).
                "name": "Budget Inn",
                "rate_per_night": {"extracted_lowest": 80},
            },
        ]
    }
    session = FakeSession(get_handler=lambda url, kw: FakeResponse(payload))
    provider = SerpApiProvider("key", session=session)

    offers = provider.search(make_query())

    assert len(offers) == 2
    lumiere = offers[0]
    assert lumiere.hotel_name == "Hotel Lumiere"
    assert lumiere.price == 360.0
    assert lumiere.price_per_night == 120.0
    assert lumiere.rating == 4.5
    assert lumiere.query_label == "Paris"

    budget = offers[1]
    assert budget.price_per_night == 80.0
    assert budget.price == 240.0  # 80 * 3 nights


def test_passes_expected_params():
    captured = {}

    def handler(url, kwargs):
        captured.update(kwargs["params"])
        return FakeResponse({"properties": []})

    session = FakeSession(get_handler=handler)
    SerpApiProvider("secret-key", session=session).search(make_query())

    assert captured["engine"] == "google_hotels"
    assert captured["check_in_date"] == "2026-07-01"
    assert captured["check_out_date"] == "2026-07-04"
    assert captured["currency"] == "EUR"
    assert captured["api_key"] == "secret-key"


def test_api_error_raises_provider_error():
    session = FakeSession(
        get_handler=lambda url, kw: FakeResponse({"error": "Invalid API key"})
    )
    provider = SerpApiProvider("key", session=session)
    with pytest.raises(ProviderError):
        provider.search(make_query())


def test_requires_api_key():
    with pytest.raises(ValueError):
        SerpApiProvider("")
