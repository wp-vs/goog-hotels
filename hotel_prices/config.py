"""Configuration loading.

Settings come from environment variables (12-factor style), optionally
seeded from a ``.env`` file and/or a YAML config file. Precedence, lowest to
highest: YAML file -> .env -> real environment variables.

Secrets (API keys, service-account path) should live in the environment or
.env, never in committed YAML.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:  # optional dependency, only needed if a .env file is used
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - dotenv is in requirements
    load_dotenv = None

try:
    import yaml
except ImportError:  # pragma: no cover - PyYAML is in requirements
    yaml = None


@dataclass
class Config:
    # Google Sheets
    spreadsheet_id: str = ""
    queries_tab: str = "Queries"
    prices_tab: str = "Prices"
    service_account_file: str = ""

    # SerpApi
    serpapi_api_key: str = ""
    serpapi_gl: str = "us"
    serpapi_hl: str = "en"

    # Amadeus
    amadeus_client_id: str = ""
    amadeus_client_secret: str = ""
    amadeus_base_url: str = "https://test.api.amadeus.com"
    amadeus_max_hotels: int = 20

    def validate_for_refresh(self) -> None:
        """Raise ``ValueError`` if required Sheets settings are missing."""
        missing = []
        if not self.spreadsheet_id:
            missing.append("HOTEL_SPREADSHEET_ID")
        if not self.service_account_file:
            missing.append("GOOGLE_SERVICE_ACCOUNT_FILE")
        if missing:
            raise ValueError(
                "Missing required configuration: " + ", ".join(missing)
            )


def _yaml_values(path: Path) -> dict[str, Any]:
    if yaml is None:
        raise RuntimeError("PyYAML is required to read a config file")
    data = yaml.safe_load(path.read_text()) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Config file {path} must contain a mapping")
    return data


def load_config(
    config_file: str | os.PathLike[str] | None = None,
    env_file: str | os.PathLike[str] | None = ".env",
) -> Config:
    """Build a :class:`Config` from YAML, .env, and the environment."""
    # 1. Load .env into the environment if present.
    if env_file and load_dotenv is not None and Path(env_file).exists():
        load_dotenv(env_file)

    # 2. Start from YAML defaults (non-secret structure/overrides).
    cfg = Config()
    if config_file and Path(config_file).exists():
        values = _yaml_values(Path(config_file))
        for key, value in values.items():
            if hasattr(cfg, key):
                setattr(cfg, key, value)

    # 3. Environment variables win.
    env_map = {
        "spreadsheet_id": "HOTEL_SPREADSHEET_ID",
        "queries_tab": "HOTEL_QUERIES_TAB",
        "prices_tab": "HOTEL_PRICES_TAB",
        "service_account_file": "GOOGLE_SERVICE_ACCOUNT_FILE",
        "serpapi_api_key": "SERPAPI_API_KEY",
        "serpapi_gl": "SERPAPI_GL",
        "serpapi_hl": "SERPAPI_HL",
        "amadeus_client_id": "AMADEUS_CLIENT_ID",
        "amadeus_client_secret": "AMADEUS_CLIENT_SECRET",
        "amadeus_base_url": "AMADEUS_BASE_URL",
    }
    for attr, env_name in env_map.items():
        if (value := os.environ.get(env_name)) not in (None, ""):
            setattr(cfg, attr, value)

    if (raw := os.environ.get("AMADEUS_MAX_HOTELS")):
        try:
            cfg.amadeus_max_hotels = int(raw)
        except ValueError:
            pass

    return cfg
