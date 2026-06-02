# goog-hotels — live hotel prices in Google Sheets

Pull live hotel prices into a Google Sheet on demand (or on a schedule). You
keep a **`Queries`** tab describing what to price — location/city, dates,
guests — and the tool fetches prices from **SerpApi (Google Hotels)** and/or
**Amadeus** and writes them into a **`Prices`** tab.

```
Queries tab  ──▶  hotel_prices (Python)  ──▶  Prices tab
                  ├─ SerpApi  (Google Hotels)
                  └─ Amadeus  (official hotel offers)
```

## How it works

- **Providers** are pluggable. Each turns a query into normalized offers; you
  can run SerpApi, Amadeus, or both. Whichever credentials you supply are the
  ones that get used.
- The **engine** runs every query against its provider(s), collecting results
  and per-row errors so one bad row never aborts the batch.
- The **Sheets** layer reads the `Queries` tab and rewrites the `Prices` tab
  in one update each run (so stale prices never linger).

## Requirements

- Python 3.10+
- A Google Cloud **service account** with the Sheets API enabled
- At least one data provider:
  - **SerpApi** API key (free tier ~100 searches/mo) — closest to real Google
    Hotels results, searches by free text.
  - **Amadeus** Self-Service client ID + secret (free test tier) — official
    hotel offers, searches by **IATA city code** (e.g. `PAR`, `NYC`).

## Setup

> **New here?** Follow the step-by-step [**SETUP.md**](SETUP.md) walkthrough — it
> covers the Google Cloud + sharing steps and uses the `doctor`/`bootstrap`
> helper commands to verify everything. The condensed version is below.

### 1. Install

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Google service account (one time)

1. In [Google Cloud Console](https://console.cloud.google.com/), create a
   project and a **service account**, then create a **JSON key** for it.
2. Enable the **Google Sheets API** (and **Google Drive API**) for the project.
3. Save the JSON key as `service_account.json` in this folder.
4. Open your spreadsheet and **Share** it with the service account's email
   (looks like `name@project.iam.gserviceaccount.com`) as **Editor**.

### 3. Provider credentials

- **SerpApi:** sign up at https://serpapi.com/ and copy your API key.
- **Amadeus:** register at https://developers.amadeus.com/, create an app, and
  copy the **API Key** (client ID) and **API Secret**.

### 4. Configure

```bash
cp .env.example .env       # fill in IDs / keys
# optional, non-secret overrides:
cp config.example.yaml config.yaml
```

At minimum set `HOTEL_SPREADSHEET_ID` (the long ID in the sheet URL) and
`GOOGLE_SERVICE_ACCOUNT_FILE`, plus at least one provider's credentials.

### 5. Lay out the `Queries` tab

Row 1 is the header. Recognized columns (case-insensitive):

| Label | Query | City code | Check-in | Check-out | Adults | Children | Currency | Provider |
|-------|-------|-----------|----------|-----------|--------|----------|----------|----------|
| Paris July | hotels in Paris | PAR | 2026-07-01 | 2026-07-04 | 2 | 0 | EUR | all |
| NYC trip | Times Square hotels | NYC | 2026-08-10 | 2026-08-12 | 2 | 1 | USD | serpapi |

- `Query` is used by **SerpApi**; `City code` (IATA) is used by **Amadeus**.
- `Provider` may be `serpapi`, `amadeus`, or `all` (default).
- Dates accept `YYYY-MM-DD` or `MM/DD/YYYY`.

## Usage

```bash
# Verify config + Google Sheets connection (prints the email to share with)
python -m hotel_prices.cli doctor

# Create the Queries tab with headers + sample rows
python -m hotel_prices.cli bootstrap

# Show which providers are configured
python -m hotel_prices.cli providers

# Fetch and print prices WITHOUT touching the sheet
python -m hotel_prices.cli refresh --dry-run

# Fetch prices and rewrite the Prices tab
python -m hotel_prices.cli refresh -v
```

The `Prices` tab is rewritten each run with these columns: Label, Provider,
Hotel, Check-in, Check-out, Total price, Per night, Currency, Rating, Address,
Link, Fetched at (UTC).

## Keeping prices "live" (scheduling)

"Live" here means re-run on a schedule — provider APIs don't push updates. Pick
whatever fits:

- **cron** (local/server):
  ```cron
  */30 * * * * cd /path/to/goog-hotels && .venv/bin/python -m hotel_prices.cli refresh
  ```
- **GitHub Actions** on a `schedule:` trigger, with secrets stored as repo
  secrets and the service-account JSON written from a secret at run time.
- A small always-on host (Cloud Run job, a VM, etc.).

Mind your provider quotas: each query row = one (SerpApi) or a few (Amadeus)
API calls per run.

## Alternative: Apps Script custom function

If you'd rather have a `=HOTELPRICE(...)` formula recalculate inside the sheet
with **no separate backend**, that has to be written in Google Apps Script
(JavaScript), since Apps Script can't run Python. The trade-off: it's simpler
to deploy but harder to test, version, and rate-limit, and Google caps custom
functions at ~30s. This repo takes the Python-backend route (your stated
preference) because it's testable and works for batch/scheduled refreshes. If
you want the Apps Script version too, it's straightforward to add as a sibling.

## Development

```bash
pip install pytest
python -m pytest -q
```

Tests run fully offline — providers are exercised through a fake HTTP session
(`tests/conftest.py`), so no API keys or network are needed.

## Project layout

```
hotel_prices/
  models.py            HotelQuery, HotelOffer, sheet headers
  config.py            env/.env/YAML configuration
  queries.py           parse Queries-tab rows -> HotelQuery
  engine.py            run queries against providers (pure, I/O-free)
  sheets.py            gspread read/write
  cli.py               command-line entry point
  providers/
    base.py            HotelProvider interface + ProviderError
    serpapi.py         SerpApi Google Hotels
    amadeus.py         Amadeus hotel offers
    __init__.py        build_providers() factory
tests/                 offline unit tests
```

## Notes & limitations

- No official public Google Hotels API exists; SerpApi is the documented way to
  read Google Hotels results. Direct scraping is brittle and against Google's
  ToS, so it isn't used here.
- Amadeus searches by city and returns its own inventory — results won't match
  Google's exactly. Its **test** environment returns limited/cached data; use a
  production key for real coverage.
- Secrets live in `.env` / the environment, never in committed files. `.env`,
  `service_account.json`, and `config.yaml` are gitignored.
```
