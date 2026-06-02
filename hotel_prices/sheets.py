"""Google Sheets read/write via gspread + a service account.

Setup (one time):
    1. In Google Cloud, create a service account and download its JSON key.
    2. Enable the Google Sheets API and Google Drive API for the project.
    3. Share the target spreadsheet with the service account's email
       (``...@...gserviceaccount.com``) as an Editor.
    4. Point GOOGLE_SERVICE_ACCOUNT_FILE at the downloaded JSON key.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import gspread
from google.oauth2.service_account import Credentials

from .models import SHEET_HEADERS, HotelOffer
from .queries import QUERY_HEADERS, sample_query_rows

if TYPE_CHECKING:
    from .config import Config

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.readonly",
]


class SheetsClient:
    """Thin wrapper around a single spreadsheet."""

    def __init__(self, config: "Config") -> None:
        self._config = config
        creds = Credentials.from_service_account_file(
            config.service_account_file, scopes=SCOPES
        )
        # The address users must share their sheet with (surfaced by `doctor`).
        self.service_account_email = creds.service_account_email
        self._gc = gspread.authorize(creds)
        self._spreadsheet = self._gc.open_by_key(config.spreadsheet_id)

    def spreadsheet_title(self) -> str:
        return self._spreadsheet.title

    def worksheet_titles(self) -> list[str]:
        return [ws.title for ws in self._spreadsheet.worksheets()]

    def ensure_queries_tab(self) -> bool:
        """Create the ``Queries`` tab with headers + sample rows if missing.

        Returns ``True`` if it was created, ``False`` if it already existed
        (in which case existing data is left untouched).
        """
        title = self._config.queries_tab
        if title in self.worksheet_titles():
            return False
        worksheet = self._spreadsheet.add_worksheet(
            title=title, rows=50, cols=len(QUERY_HEADERS)
        )
        worksheet.update(
            [QUERY_HEADERS] + sample_query_rows(),
            range_name="A1",
            value_input_option="USER_ENTERED",
        )
        return True

    def read_query_rows(self) -> list[dict[str, str]]:
        """Return the ``Queries`` tab as a list of header->value dicts."""
        worksheet = self._spreadsheet.worksheet(self._config.queries_tab)
        # get_all_records uses the first row as headers and returns dicts.
        records = worksheet.get_all_records()
        # Coerce every value to str so downstream parsing is uniform.
        return [{str(k): str(v) for k, v in row.items()} for row in records]

    def write_offers(self, offers: list[HotelOffer]) -> None:
        """Replace the contents of the ``Prices`` tab with ``offers``.

        The whole tab is rewritten each run so stale prices never linger. A
        single ``update`` call keeps us well under Sheets API rate limits.
        """
        worksheet = self._ensure_prices_tab()
        rows = [SHEET_HEADERS] + [offer.as_row() for offer in offers]
        worksheet.clear()
        worksheet.update(
            rows,
            range_name="A1",
            value_input_option="USER_ENTERED",
        )

    def _ensure_prices_tab(self):
        try:
            return self._spreadsheet.worksheet(self._config.prices_tab)
        except gspread.WorksheetNotFound:
            return self._spreadsheet.add_worksheet(
                title=self._config.prices_tab,
                rows=100,
                cols=len(SHEET_HEADERS),
            )
