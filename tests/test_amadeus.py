from datetime import date

import pytest

from hotel_prices.models import HotelQuery
from hotel_prices.providers.amadeus import AmadeusProvider
from hotel_prices.providers.base import ProviderError
from tests.conftest import FakeResponse, FakeSession


def make_query(city_code="PAR"):
    return HotelQuery(
        query="",
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 3),
        currency="EUR",
        city_code=city_code,
        provider="amadeus",
        label="Paris",
    )


def build_session():
    def post_handler(url, kwargs):
        assert url.endswith("/v1/security/oauth2/token")
        return FakeResponse({"access_token": "tok", "expires_in": 1800})

    def get_handler(url, kwargs):
        if url.endswith("/by-city"):
            return FakeResponse(
                {"data": [{"hotelId": "AAA"}, {"hotelId": "BBB"}]}
            )
        if url.endswith("/hotel-offers"):
            return FakeResponse(
                {
                    "data": [
                        {
                            "hotel": {
                                "name": "Hotel Lumiere",
                                "rating": "4",
                                "latitude": 48.86,
                                "longitude": 2.33,
                            },
                            "offers": [
                                {"price": {"total": "300.00", "currency": "EUR"}},
                                {"price": {"total": "250.00", "currency": "EUR"}},
                            ],
                        }
                    ]
                }
            )
        raise AssertionError(f"unexpected URL {url}")

    return FakeSession(get_handler=get_handler, post_handler=post_handler)


def test_search_flow_picks_cheapest_offer():
    session = build_session()
    provider = AmadeusProvider("id", "secret", session=session)

    offers = provider.search(make_query())

    assert len(offers) == 1
    offer = offers[0]
    assert offer.hotel_name == "Hotel Lumiere"
    assert offer.price == 250.0  # cheapest of the two
    assert offer.price_per_night == 125.0  # 250 / 2 nights
    assert offer.currency == "EUR"
    assert offer.rating == 4.0
    assert offer.query_label == "Paris"


def test_token_is_reused_across_calls():
    session = build_session()
    provider = AmadeusProvider("id", "secret", session=session)
    provider.search(make_query())
    provider.search(make_query())
    post_calls = [c for c in session.calls if c[0] == "POST"]
    assert len(post_calls) == 1  # token cached, only authed once


def test_missing_city_code_raises():
    provider = AmadeusProvider("id", "secret", session=build_session())
    with pytest.raises(ProviderError):
        provider.search(make_query(city_code=None))


def test_requires_credentials():
    with pytest.raises(ValueError):
        AmadeusProvider("", "")
