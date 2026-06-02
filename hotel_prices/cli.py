"""Command-line entry point.

Usage:
    python -m hotel_prices.cli doctor             # verify setup / connection
    python -m hotel_prices.cli bootstrap          # create the Queries tab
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


def _open_sheets(config):
    """Construct a :class:`SheetsClient`, returning ``(client, error)``.

    Translates the common connection failures into one-line, actionable
    messages instead of letting a raw traceback escape.
    """
    import gspread

    from .sheets import SheetsClient

    try:
        return SheetsClient(config), None
    except FileNotFoundError:
        return None, (
            f"Service-account key not found: {config.service_account_file}"
        )
    except gspread.SpreadsheetNotFound:
        return None, (
            "Spreadsheet not found. Check HOTEL_SPREADSHEET_ID, and make sure "
            "the sheet is shared with the service-account email."
        )
    except gspread.exceptions.APIError as exc:
        return None, (
            f"Google API error opening the sheet: {exc}. This usually means the "
            "sheet isn't shared with the service account, or the Sheets/Drive "
            "API isn't enabled for the project."
        )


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

    client, error = _open_sheets(config)
    if error:
        print(error, file=sys.stderr)
        print("Run `doctor` to diagnose the connection.", file=sys.stderr)
        return 2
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


def cmd_doctor(args) -> int:
    """Step-by-step setup check. Prints a ✓/✗ checklist; non-zero on failure."""
    config = load_config(config_file=args.config)
    ok = "  ✓"
    bad = "  ✗"

    # 1. Required config present.
    try:
        config.validate_for_refresh()
        print(f"{ok} config: spreadsheet ID and service-account file are set")
    except ValueError as exc:
        print(f"{bad} config: {exc}")
        print("       Set these in .env (see .env.example), then re-run doctor.")
        return 2

    # 2. Providers.
    providers = build_providers(config)
    if providers:
        print(f"{ok} providers: {', '.join(sorted(providers))}")
    else:
        print(f"{bad} providers: none configured")
        print("       Set SERPAPI_API_KEY and/or AMADEUS_CLIENT_ID + "
              "AMADEUS_CLIENT_SECRET (refresh needs at least one).")

    # 3. Load credentials to surface the service-account email *before* we try
    #    to open the sheet, since sharing with it is the usual fix.
    try:
        from google.oauth2.service_account import Credentials

        from .sheets import SCOPES

        creds = Credentials.from_service_account_file(
            config.service_account_file, scopes=SCOPES
        )
    except FileNotFoundError:
        print(f"{bad} service account: key file not found at "
              f"{config.service_account_file}")
        return 2
    except Exception as exc:  # malformed key, etc.
        print(f"{bad} service account: could not load key: {exc}")
        return 2
    print(f"{ok} service account: {creds.service_account_email}")
    print("       → share your Google Sheet with this address as Editor.")

    # 4. Open the spreadsheet.
    client, error = _open_sheets(config)
    if error:
        print(f"{bad} spreadsheet: {error}")
        return 2
    print(f"{ok} spreadsheet: opened “{client.spreadsheet_title()}”")

    # 5. Queries tab.
    titles = client.worksheet_titles()
    if config.queries_tab in titles:
        rows = client.read_query_rows()
        print(f"{ok} '{config.queries_tab}' tab: found ({len(rows)} data row(s))")
    else:
        print(f"{bad} '{config.queries_tab}' tab: missing")
        print("       Run `bootstrap` to create it with headers + sample rows.")
        return 1

    # 6. Prices tab is created automatically on first refresh.
    state = "found" if config.prices_tab in titles else "will be created on refresh"
    print(f"{ok} '{config.prices_tab}' tab: {state}")

    if not providers:
        print("\nAlmost there: add a provider key, then run `refresh --dry-run`.")
        return 1
    print("\nAll set. Try: python -m hotel_prices.cli refresh --dry-run")
    return 0


def cmd_bootstrap(args) -> int:
    """Create the Queries tab with headers + sample rows if it doesn't exist."""
    config = load_config(config_file=args.config)
    try:
        config.validate_for_refresh()
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        print("See .env.example for the required settings.", file=sys.stderr)
        return 2

    client, error = _open_sheets(config)
    if error:
        print(error, file=sys.stderr)
        print("Run `doctor` to diagnose the connection.", file=sys.stderr)
        return 2

    if client.ensure_queries_tab():
        print(f"Created '{config.queries_tab}' tab with headers and sample rows.")
        print("Edit those rows in the sheet, then run `refresh --dry-run`.")
    else:
        print(f"'{config.queries_tab}' tab already exists — left it unchanged.")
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

    p_doctor = sub.add_parser(
        "doctor", help="Verify configuration and the Google Sheets connection."
    )
    p_doctor.set_defaults(func=cmd_doctor)

    p_bootstrap = sub.add_parser(
        "bootstrap", help="Create the Queries tab with headers and sample rows."
    )
    p_bootstrap.set_defaults(func=cmd_bootstrap)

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
