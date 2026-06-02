"""Provider registry and factory."""

from __future__ import annotations

from ..config import Config
from .amadeus import AmadeusProvider
from .base import HotelProvider, ProviderError
from .serpapi import SerpApiProvider

__all__ = [
    "HotelProvider",
    "ProviderError",
    "SerpApiProvider",
    "AmadeusProvider",
    "build_providers",
]


def build_providers(config: Config) -> dict[str, HotelProvider]:
    """Instantiate every provider for which credentials are configured.

    Returns a mapping of provider name -> instance. Providers without
    credentials are simply skipped, so the tool runs with whatever subset of
    APIs the user has set up.
    """
    providers: dict[str, HotelProvider] = {}

    if config.serpapi_api_key:
        providers[SerpApiProvider.name] = SerpApiProvider(
            config.serpapi_api_key,
            gl=config.serpapi_gl,
            hl=config.serpapi_hl,
        )

    if config.amadeus_client_id and config.amadeus_client_secret:
        providers[AmadeusProvider.name] = AmadeusProvider(
            config.amadeus_client_id,
            config.amadeus_client_secret,
            base_url=config.amadeus_base_url,
            max_hotels=config.amadeus_max_hotels,
        )

    return providers
