"""Core data structures shared across providers and the Sheets layer."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone


@dataclass
class HotelQuery:
    """A single request for hotel pricing.

    One ``HotelQuery`` typically maps to one row in the spreadsheet's
    ``Queries`` tab. ``query`` is a free-text location or hotel name used by
    SerpApi; ``city_code`` is the IATA city code (e.g. ``PAR``, ``NYC``) used
    by Amadeus, which searches by city rather than free text.
    """

    query: str
    check_in: date
    check_out: date
    adults: int = 2
    children: int = 0
    currency: str = "USD"
    city_code: str | None = None
    # Which provider(s) to use: "serpapi", "amadeus", or "all".
    provider: str = "all"
    # Free-form label echoed back into results so users can group rows.
    label: str = ""

    @property
    def nights(self) -> int:
        return max((self.check_out - self.check_in).days, 0)


@dataclass
class HotelOffer:
    """A normalized price result from any provider."""

    provider: str
    hotel_name: str
    check_in: date
    check_out: date
    price: float | None
    currency: str
    price_per_night: float | None = None
    rating: float | None = None
    address: str | None = None
    link: str | None = None
    query_label: str = ""
    fetched_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    def as_row(self) -> list[str]:
        """Render the offer as a flat list of cells for a spreadsheet row.

        The column order here must match :data:`SHEET_HEADERS`.
        """

        def fmt_money(value: float | None) -> str:
            return "" if value is None else f"{value:.2f}"

        return [
            self.query_label,
            self.provider,
            self.hotel_name,
            self.check_in.isoformat(),
            self.check_out.isoformat(),
            fmt_money(self.price),
            fmt_money(self.price_per_night),
            self.currency,
            "" if self.rating is None else f"{self.rating:g}",
            self.address or "",
            self.link or "",
            self.fetched_at.isoformat(timespec="seconds"),
        ]


# Header row written above offer rows; order matches HotelOffer.as_row().
SHEET_HEADERS: list[str] = [
    "Label",
    "Provider",
    "Hotel",
    "Check-in",
    "Check-out",
    "Total price",
    "Per night",
    "Currency",
    "Rating",
    "Address",
    "Link",
    "Fetched at (UTC)",
]
