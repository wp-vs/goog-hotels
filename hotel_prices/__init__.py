"""Read live hotel prices into Google Sheets.

Public surface:
    from hotel_prices import load_config, build_providers, refresh
"""

from __future__ import annotations

from .config import Config, load_config
from .engine import RefreshResult, refresh
from .models import HotelOffer, HotelQuery
from .providers import build_providers

__all__ = [
    "Config",
    "load_config",
    "build_providers",
    "refresh",
    "RefreshResult",
    "HotelOffer",
    "HotelQuery",
]

__version__ = "0.1.0"
