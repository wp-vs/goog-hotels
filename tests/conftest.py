"""Shared test helpers: a fake requests session for offline provider tests."""

from __future__ import annotations

import json as _json
from dataclasses import dataclass, field
from typing import Any, Callable


class FakeResponse:
    def __init__(self, payload: Any, status: int = 200):
        self._payload = payload
        self.status_code = status

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            import requests

            raise requests.HTTPError(f"status {self.status_code}")

    def json(self) -> Any:
        if isinstance(self._payload, str):
            return _json.loads(self._payload)
        return self._payload


@dataclass
class FakeSession:
    """Records calls and returns queued responses.

    ``get_handler``/``post_handler`` receive (url, kwargs) and return a
    FakeResponse, allowing per-URL routing in tests.
    """

    get_handler: Callable[[str, dict], FakeResponse] | None = None
    post_handler: Callable[[str, dict], FakeResponse] | None = None
    calls: list[tuple[str, str, dict]] = field(default_factory=list)

    def get(self, url, **kwargs) -> FakeResponse:
        self.calls.append(("GET", url, kwargs))
        assert self.get_handler, "no GET handler configured"
        return self.get_handler(url, kwargs)

    def post(self, url, **kwargs) -> FakeResponse:
        self.calls.append(("POST", url, kwargs))
        assert self.post_handler, "no POST handler configured"
        return self.post_handler(url, kwargs)
