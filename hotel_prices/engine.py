"""Refresh orchestration: turn queries into offers using the providers.

This layer is deliberately free of I/O for spreadsheets and credentials so it
can be unit-tested with fake providers.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from .models import HotelOffer, HotelQuery
from .providers.base import HotelProvider, ProviderError

logger = logging.getLogger(__name__)


@dataclass
class RefreshResult:
    offers: list[HotelOffer] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def _providers_for(query: HotelQuery, available: dict[str, HotelProvider]):
    """Yield the providers a query should run against.

    ``provider == "all"`` fans out to every configured provider; otherwise we
    use just the named one (skipping it silently if it isn't configured, which
    is surfaced as an error by the caller).
    """
    if query.provider == "all":
        return list(available.values())
    chosen = available.get(query.provider)
    return [chosen] if chosen else []


def refresh(
    queries: list[HotelQuery],
    providers: dict[str, HotelProvider],
) -> RefreshResult:
    """Run every query against its provider(s), collecting offers and errors."""
    result = RefreshResult()
    if not providers:
        result.errors.append(
            "No providers configured. Set SerpApi and/or Amadeus credentials."
        )
        return result

    for index, query in enumerate(queries, start=1):
        targets = _providers_for(query, providers)
        if not targets:
            result.errors.append(
                f"Row {index} ({query.label or query.query!r}): provider "
                f"{query.provider!r} requested but not configured."
            )
            continue

        for provider in targets:
            try:
                found = provider.search(query)
            except ProviderError as exc:
                msg = (
                    f"Row {index} ({query.label or query.query!r}) "
                    f"via {provider.name}: {exc}"
                )
                logger.warning(msg)
                result.errors.append(msg)
                continue
            logger.info(
                "Row %d (%s) via %s: %d offer(s)",
                index,
                query.label or query.query,
                provider.name,
                len(found),
            )
            result.offers.extend(found)

    return result
