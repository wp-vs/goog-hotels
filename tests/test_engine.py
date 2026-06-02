from datetime import date

from hotel_prices.engine import refresh
from hotel_prices.models import HotelOffer, HotelQuery
from hotel_prices.providers.base import HotelProvider, ProviderError


class FakeProvider(HotelProvider):
    def __init__(self, name, *, fail=False):
        self.name = name
        self.fail = fail
        self.seen = []

    def search(self, query):
        self.seen.append(query)
        if self.fail:
            raise ProviderError("boom")
        return [
            HotelOffer(
                provider=self.name,
                hotel_name=f"{self.name}-hotel",
                check_in=query.check_in,
                check_out=query.check_out,
                price=100.0,
                currency=query.currency,
                query_label=query.label,
            )
        ]


def make_query(provider="all", label="q"):
    return HotelQuery(
        query="x",
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 2),
        provider=provider,
        label=label,
    )


def test_all_fans_out_to_every_provider():
    providers = {"serpapi": FakeProvider("serpapi"), "amadeus": FakeProvider("amadeus")}
    result = refresh([make_query("all")], providers)
    assert len(result.offers) == 2
    assert {o.provider for o in result.offers} == {"serpapi", "amadeus"}
    assert not result.errors


def test_named_provider_only():
    providers = {"serpapi": FakeProvider("serpapi"), "amadeus": FakeProvider("amadeus")}
    result = refresh([make_query("serpapi")], providers)
    assert len(result.offers) == 1
    assert result.offers[0].provider == "serpapi"


def test_provider_error_collected_not_raised():
    providers = {"serpapi": FakeProvider("serpapi", fail=True)}
    result = refresh([make_query("serpapi")], providers)
    assert result.offers == []
    assert len(result.errors) == 1
    assert "boom" in result.errors[0]


def test_requested_provider_not_configured():
    providers = {"serpapi": FakeProvider("serpapi")}
    result = refresh([make_query("amadeus")], providers)
    assert result.offers == []
    assert any("not configured" in e for e in result.errors)


def test_no_providers_at_all():
    result = refresh([make_query("all")], {})
    assert result.offers == []
    assert result.errors
