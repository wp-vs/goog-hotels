# Setup walkthrough — connecting to a Google Sheet

This guide takes you from nothing to live prices in a sheet, for **running the
refresh manually** from your own machine. It uses two helper commands:

- `doctor` — checks your setup and tells you exactly what's wrong (including the
  email address to share your sheet with — the step people miss most).
- `bootstrap` — creates the `Queries` tab for you, with the right headers and a
  couple of sample rows.

Work top to bottom; re-run `doctor` whenever it tells you to.

---

## 1. Install

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Create a Google service account + key

A *service account* is a robot Google user that the tool logs in as.

1. Go to the [Google Cloud Console](https://console.cloud.google.com/) and
   create (or pick) a project.
2. **Enable APIs:** APIs & Services → Library → enable both
   **Google Sheets API** and **Google Drive API**.
3. **Create the account:** APIs & Services → Credentials → *Create credentials*
   → *Service account*. Give it any name; no roles are required. Click *Done*.
4. **Make a key:** click the new service account → *Keys* tab → *Add key* →
   *Create new key* → **JSON** → *Create*. A `.json` file downloads.
5. Save that file into this project folder as **`service_account.json`**.
   (It's gitignored, so it won't be committed.)

## 3. Point the tool at your sheet

1. Open (or create) the Google Sheet you want prices in.
2. Copy its **ID** from the URL — the long part between `/d/` and `/edit`:
   `https://docs.google.com/spreadsheets/d/`**`THIS_IS_THE_ID`**`/edit`
3. Create your `.env`:
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set at least:
   ```
   HOTEL_SPREADSHEET_ID=THIS_IS_THE_ID
   GOOGLE_SERVICE_ACCOUNT_FILE=service_account.json
   ```

## 4. Run `doctor` and share the sheet

```bash
python -m hotel_prices.cli doctor
```

It prints a checklist. The important line looks like:

```
  ✓ service account: my-bot@my-project.iam.gserviceaccount.com
       → share your Google Sheet with this address as Editor.
```

**Copy that email**, then in your Google Sheet click **Share**, paste it, set it
to **Editor**, and send. (No real email is delivered — it just grants access.)

Re-run `doctor`. The "spreadsheet" check should now pass:

```
  ✓ spreadsheet: opened “My Hotel Sheet”
```

> If it still fails: double-check the spreadsheet ID, that you shared with the
> exact email shown, and that both the Sheets API **and** Drive API are enabled.

## 5. Add a price provider

You need at least one. SerpApi is the quickest to start with.

- **SerpApi (Google Hotels):** sign up at https://serpapi.com/, copy your API
  key, and add to `.env`:
  ```
  SERPAPI_API_KEY=your_key_here
  ```
- **Amadeus (optional):** register at https://developers.amadeus.com/, create an
  app, and add its key/secret:
  ```
  AMADEUS_CLIENT_ID=your_client_id
  AMADEUS_CLIENT_SECRET=your_client_secret
  ```

Re-run `doctor` — the providers line should now list what you configured.

## 6. Create the `Queries` tab

```bash
python -m hotel_prices.cli bootstrap
```

This adds a `Queries` tab with the correct headers and two sample rows. Open the
sheet and edit them. Columns:

| Column     | Meaning                                                        |
|------------|----------------------------------------------------------------|
| Label      | Free-text name for the row (optional)                          |
| Query      | Location/hotel for SerpApi, e.g. `hotels in Paris`             |
| City code  | IATA city code for Amadeus, e.g. `PAR`, `NYC`                  |
| Check-in   | `YYYY-MM-DD`                                                   |
| Check-out  | `YYYY-MM-DD`                                                   |
| Adults     | number (default 2)                                             |
| Children   | number (default 0)                                             |
| Currency   | ISO code, e.g. `USD`, `EUR`                                    |
| Provider   | `serpapi`, `amadeus`, or `all`                                 |

## 7. Fetch prices

Preview without touching the sheet:

```bash
python -m hotel_prices.cli refresh --dry-run
```

When it looks right, write results into the `Prices` tab (created automatically):

```bash
python -m hotel_prices.cli refresh
```

Open the sheet → the `Prices` tab now has a row per offer (hotel, total, per
night, currency, rating, link, and a UTC timestamp). Each `refresh` rewrites the
tab so prices stay current.

---

## Quick reference

```bash
python -m hotel_prices.cli doctor              # check setup / connection
python -m hotel_prices.cli bootstrap           # create the Queries tab
python -m hotel_prices.cli refresh --dry-run   # preview prices
python -m hotel_prices.cli refresh             # write prices to the sheet
python -m hotel_prices.cli providers           # list configured providers
```

## Next steps

To keep prices refreshing automatically (cron / GitHub Actions) instead of
running by hand, see the **"Keeping prices live (scheduling)"** section in
[`README.md`](README.md).
