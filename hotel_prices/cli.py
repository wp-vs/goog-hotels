"""Command-line entry point.

Usage:
    python -m hotel_prices.cli refresh            # read Queries, write Prices
    python -m hotel_prices.cli refresh --dry-run  # fetch + print, don't write
    python -m hotel_prices.cli providers          # show configured providers
"""

from __future__ import annotations

import argparse
import logging
import sys

from .config import load_config
from .engine import refresh
from .providers import build_providers
from .queries import QueryParseError, row_to_query


def _build_queries(rows, errors):
    queries = []
    for index, raw in enumerate(rows, start=1):
        # Skip fully blank rows.
        if not any((v or "").strip() for v in raw.values()):
            continue
        try:
            queries.append(row_to_query(raw))
        except QueryParseError as exc:
            errors.append(f"Row {index}: {exc}")
    return queries


def cmd_refresh(args) -> int:
    config = load_config(config_file=args.config)
    try:
        config.validate_for_refresh()
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        print("See .env.example for the required settings.", file=sys.stderr)
        return 2

    providers = build_providers(config)
    if not providers:
        print(
            "No providers configured. Set SERPAPI_API_KEY and/or "
            "AMADEUS_CLIENT_ID + AMADEUS_CLIENT_SECRET.",
            file=sys.stderr,
        )
        return 2

    # Import here so a dry-run without Sheets creds can still parse queries
    # in tests; but a real refresh needs the Sheets client.
    from .sheets import SheetsClient

    client = SheetsClient(config)
    rows = client.read_query_rows()

    parse_errors: list[str] = []
    queries = _build_queries(rows, parse_errors)
    for err in parse_errors:
        print(f"  skipped: {err}", file=sys.stderr)

    if not queries:
        print("No valid query rows found in the Queries tab.", file=sys.stderr)
        return 1

    print(f"Fetching prices for {len(queries)} quer(y/ies) "
          f"using: {', '.join(sorted(providers))}")
    result = refresh(queries, providers)

    for err in result.errors:
        print(f"  warning: {err}", file=sys.stderr)

    print(f"Collected {len(result.offers)} offer(s).")

    if args.dry_run:
        for offer in result.offers:
            price = "n/a" if offer.price is None else f"{offer.price:.2f}"
            print(f"  [{offer.provider}] {offer.hotel_name}: "
                  f"{price} {offer.currency}")
        print("(dry run — nothing written to the sheet)")
        return 0

    client.write_offers(result.offers)
    print(f"Wrote {len(result.offers)} row(s) to '{config.prices_tab}'.")
    return 0


def cmd_providers(args) -> int:
    config = load_config(config_file=args.config)
    providers = build_providers(config)
    if not providers:
        print("No providers configured.")
    else:
        print("Configured providers: " + ", ".join(sorted(providers)))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="hotel-prices",
        description="Read live hotel prices into a Google Sheet.",
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to a YAML config file (optional; default: config.yaml).",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Verbose logging."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_refresh = sub.add_parser("refresh", help="Fetch prices and update the sheet.")
    p_refresh.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and print prices without writing to the sheet.",
    )
    p_refresh.set_defaults(func=cmd_refresh)

    p_providers = sub.add_parser("providers", help="List configured providers.")
    p_providers.set_defaults(func=cmd_providers)

    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
