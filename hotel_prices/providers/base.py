"""Provider abstraction.

A provider knows how to turn a :class:`HotelQuery` into a list of
:class:`HotelOffer` objects. Concrete providers wrap a specific upstream API
(SerpApi, Amadeus, ...). Keeping a narrow interface means the CLI and Sheets
layers never need to know which upstream produced a price.
"""

from __future__ import annotations

import abc

from ..models import HotelOffer, HotelQuery


class ProviderError(RuntimeError):
    """Raised when a provider cannot fulfil a query.

    The CLI catches this per-query so one failing provider/row does not abort
    the whole refresh.
    """


class HotelProvider(abc.ABC):
    #: Stable identifier used in config, the ``provider`` query field, and the
    #: ``Provider`` column of results.
    name: str = "base"

    @abc.abstractmethod
    def search(self, query: HotelQuery) -> list[HotelOffer]:
        """Return offers for ``query``. Raise :class:`ProviderError` on failure."""
        raise NotImplementedError
