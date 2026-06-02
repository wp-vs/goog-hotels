from datetime import date, datetime, timezone

from hotel_prices.models import SHEET_HEADERS, HotelOffer


def test_as_row_matches_headers():
    offer = HotelOffer(
        provider="serpapi",
        hotel_name="Hotel Lumiere",
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 4),
        price=360.5,
        price_per_night=120.17,
        currency="EUR",
        rating=4.5,
        address="1 Rue de Rivoli",
        link="https://example.com",
        query_label="Paris",
        fetched_at=datetime(2026, 6, 2, 12, 0, tzinfo=timezone.utc),
    )
    row = offer.as_row()
    assert len(row) == len(SHEET_HEADERS)
    assert row[0] == "Paris"
    assert row[2] == "Hotel Lumiere"
    assert row[5] == "360.50"
    assert row[6] == "120.17"
    assert row[8] == "4.5"


def test_as_row_handles_missing_price():
    offer = HotelOffer(
        provider="amadeus",
        hotel_name="x",
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 2),
        price=None,
        currency="USD",
    )
    row = offer.as_row()
    assert row[5] == ""  # empty total price
    assert row[8] == ""  # empty rating
