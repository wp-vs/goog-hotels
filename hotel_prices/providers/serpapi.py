"""SerpApi Google Hotels provider.

Docs: https://serpapi.com/google-hotels-api

This is the closest thing to "live Google Hotels prices" available through a
documented API. SerpApi runs the Google Hotels search server-side and returns
structured JSON. A free tier (~100 searches/month) is enough to try it out.
"""

from __future__ import annotations

from typing import Any

import requests

from ..models import HotelOffer, HotelQuery
from .base import HotelProvider, ProviderError

SEARCH_URL = "https://serpapi.com/search.json"


class SerpApiProvider(HotelProvider):
    name = "serpapi"

    def __init__(
        self,
        api_key: str,
        *,
        gl: str = "us",
        hl: str = "en",
        timeout: float = 30.0,
        session: requests.Session | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("SerpApi requires an api_key")
        self.api_key = api_key
        self.gl = gl
        self.hl = hl
        self.timeout = timeout
        self._session = session or requests.Session()

    def search(self, query: HotelQuery) -> list[HotelOffer]:
        params = {
            "engine": "google_hotels",
            "q": query.query,
            "check_in_date": query.check_in.isoformat(),
            "check_out_date": query.check_out.isoformat(),
            "adults": query.adults,
            "children": query.children,
            "currency": query.currency,
            "gl": self.gl,
            "hl": self.hl,
            "api_key": self.api_key,
        }
        try:
            resp = self._session.get(
                SEARCH_URL, params=params, timeout=self.timeout
            )
            resp.raise_for_status()
            payload = resp.json()
        except requests.RequestException as exc:
            raise ProviderError(f"SerpApi request failed: {exc}") from exc
        except ValueError as exc:  # JSON decode error
            raise ProviderError(f"SerpApi returned invalid JSON: {exc}") from exc

        if payload.get("error"):
            raise ProviderError(f"SerpApi error: {payload['error']}")

        return self._parse(payload, query)

    def _parse(self, payload: dict[str, Any], query: HotelQuery) -> list[HotelOffer]:
        # Google Hotels results are split into "properties" (hotels) and, for
        # some queries, "ads". We read properties, which carry the rates.
        properties = payload.get("properties") or []
        offers: list[HotelOffer] = []
        for prop in properties:
            total = _money(prop.get("total_rate"))
            per_night = _money(prop.get("rate_per_night"))
            # Fall back to deriving one from the other when only one is present.
            if total is None and per_night is not None and query.nights:
                total = round(per_night * query.nights, 2)
            if per_night is None and total is not None and query.nights:
                per_night = round(total / query.nights, 2)

            offers.append(
                HotelOffer(
                    provider=self.name,
                    hotel_name=prop.get("name", "(unknown)"),
                    check_in=query.check_in,
                    check_out=query.check_out,
                    price=total,
                    price_per_night=per_night,
                    currency=query.currency,
                    rating=_as_float(prop.get("overall_rating")),
                    address=prop.get("address"),
                    link=prop.get("link"),
                    query_label=query.label,
                )
            )
        return offers


def _money(node: Any) -> float | None:
    """Extract the lowest numeric rate from a SerpApi rate node.

    Rate nodes look like ``{"lowest": "$120", "extracted_lowest": 120}``.
    Prefer the pre-extracted numeric field; fall back to stripping symbols.
    """
    if not isinstance(node, dict):
        return None
    if (extracted := node.get("extracted_lowest")) is not None:
        return _as_float(extracted)
    return _as_float(node.get("lowest"))


def _as_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    # Strip currency symbols, thousands separators, and stray text.
    cleaned = "".join(ch for ch in str(value) if ch.isdigit() or ch == ".")
    try:
        return float(cleaned) if cleaned else None
    except ValueError:
        return None
