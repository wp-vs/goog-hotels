"""Amadeus Self-Service Hotel Search provider.

Docs: https://developers.amadeus.com/self-service/category/hotels

Amadeus uses OAuth2 client-credentials auth, then offers two relevant calls:

1. Hotel List by city  -> resolve an IATA city code to a set of hotelIds.
2. Hotel Search        -> get live offers/prices for those hotelIds.

Amadeus searches by *city*, not free text, so a query must supply ``city_code``
(e.g. ``PAR``, ``LON``, ``NYC``). The default base URL is the **test**
environment; switch ``base_url`` to the production host once you have a
production key.
"""

from __future__ import annotations

import time
from typing import Any

import requests

from ..models import HotelOffer, HotelQuery
from .base import HotelProvider, ProviderError

TEST_BASE_URL = "https://test.api.amadeus.com"
PROD_BASE_URL = "https://api.amadeus.com"


class AmadeusProvider(HotelProvider):
    name = "amadeus"

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        *,
        base_url: str = TEST_BASE_URL,
        max_hotels: int = 20,
        timeout: float = 30.0,
        session: requests.Session | None = None,
    ) -> None:
        if not client_id or not client_secret:
            raise ValueError("Amadeus requires client_id and client_secret")
        self.client_id = client_id
        self.client_secret = client_secret
        self.base_url = base_url.rstrip("/")
        self.max_hotels = max_hotels
        self.timeout = timeout
        self._session = session or requests.Session()
        self._token: str | None = None
        self._token_expiry: float = 0.0

    # -- auth --------------------------------------------------------------
    def _access_token(self) -> str:
        # Reuse the cached token until ~30s before it expires.
        if self._token and time.monotonic() < self._token_expiry - 30:
            return self._token
        try:
            resp = self._session.post(
                f"{self.base_url}/v1/security/oauth2/token",
                data={
                    "grant_type": "client_credentials",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                },
                timeout=self.timeout,
            )
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestException as exc:
            raise ProviderError(f"Amadeus auth failed: {exc}") from exc
        except ValueError as exc:
            raise ProviderError(f"Amadeus auth returned invalid JSON: {exc}") from exc

        self._token = data["access_token"]
        self._token_expiry = time.monotonic() + float(data.get("expires_in", 0))
        return self._token

    def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        token = self._access_token()
        try:
            resp = self._session.get(
                f"{self.base_url}{path}",
                params=params,
                headers={"Authorization": f"Bearer {token}"},
                timeout=self.timeout,
            )
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as exc:
            raise ProviderError(f"Amadeus request to {path} failed: {exc}") from exc
        except ValueError as exc:
            raise ProviderError(f"Amadeus returned invalid JSON: {exc}") from exc

    # -- search ------------------------------------------------------------
    def search(self, query: HotelQuery) -> list[HotelOffer]:
        if not query.city_code:
            raise ProviderError(
                "Amadeus needs an IATA city_code (e.g. PAR); set the City "
                "code column for this row."
            )

        hotel_ids = self._hotel_ids_for_city(query.city_code)
        if not hotel_ids:
            return []

        payload = self._get(
            "/v3/shopping/hotel-offers",
            {
                "hotelIds": ",".join(hotel_ids),
                "checkInDate": query.check_in.isoformat(),
                "checkOutDate": query.check_out.isoformat(),
                "adults": query.adults,
                "currency": query.currency,
                "bestRateOnly": "true",
            },
        )
        return self._parse_offers(payload, query)

    def _hotel_ids_for_city(self, city_code: str) -> list[str]:
        data = self._get(
            "/v1/reference-data/locations/hotels/by-city",
            {"cityCode": city_code},
        )
        hotels = data.get("data") or []
        ids = [h["hotelId"] for h in hotels if h.get("hotelId")]
        return ids[: self.max_hotels]

    def _parse_offers(
        self, payload: dict[str, Any], query: HotelQuery
    ) -> list[HotelOffer]:
        offers: list[HotelOffer] = []
        for entry in payload.get("data") or []:
            hotel = entry.get("hotel") or {}
            hotel_offers = entry.get("offers") or []
            if not hotel_offers:
                continue
            # Each hotel returns one or more room offers; take the cheapest.
            best = min(hotel_offers, key=_offer_total)
            total = _offer_total(best)
            currency = (best.get("price") or {}).get("currency") or query.currency
            per_night = (
                round(total / query.nights, 2)
                if total is not None and query.nights
                else None
            )
            offers.append(
                HotelOffer(
                    provider=self.name,
                    hotel_name=hotel.get("name", "(unknown)"),
                    check_in=query.check_in,
                    check_out=query.check_out,
                    price=total,
                    price_per_night=per_night,
                    currency=currency,
                    rating=_as_float(hotel.get("rating")),
                    address=_format_address(hotel),
                    link=None,
                    query_label=query.label,
                )
            )
        return offers


def _offer_total(offer: dict[str, Any]) -> float:
    """Total price of an Amadeus room offer; inf when missing so min() skips it."""
    raw = (offer.get("price") or {}).get("total")
    value = _as_float(raw)
    return value if value is not None else float("inf")


def _format_address(hotel: dict[str, Any]) -> str | None:
    lat = hotel.get("latitude")
    lon = hotel.get("longitude")
    if lat is not None and lon is not None:
        return f"{lat},{lon}"
    return None


def _as_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
