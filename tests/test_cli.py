"""Offline tests for the doctor/bootstrap CLI wiring and query scaffolding."""

from __future__ import annotations

import pytest

from hotel_prices import cli
from hotel_prices.config import Config
from hotel_prices.queries import QUERY_HEADERS, sample_query_rows


# --- pure helpers ---------------------------------------------------------
def test_sample_rows_align_to_headers():
    rows = sample_query_rows()
    assert rows, "expected at least one sample row"
    for row in rows:
        assert len(row) == len(QUERY_HEADERS)


# --- fakes ----------------------------------------------------------------
class FakeSheets:
    """Stand-in for SheetsClient with no network."""

    def __init__(self, config, *, titles=None, created=True):
        self.config = config
        self._titles = titles if titles is not None else ["Queries"]
        self._created = created
        self.service_account_email = "svc@project.iam.gserviceaccount.com"
        self.ensure_called = False

    def spreadsheet_title(self):
        return "My Hotel Sheet"

    def worksheet_titles(self):
        return list(self._titles)

    def read_query_rows(self):
        return [{"Query": "x"}]

    def ensure_queries_tab(self):
        self.ensure_called = True
        return self._created


def _config(**over):
    cfg = Config(
        spreadsheet_id="abc123",
        service_account_file="service_account.json",
    )
    for k, v in over.items():
        setattr(cfg, k, v)
    return cfg


class _Args:
    config = "config.yaml"


# --- bootstrap ------------------------------------------------------------
def test_bootstrap_creates_tab(monkeypatch, capsys):
    fake = FakeSheets(_config(), created=True)
    monkeypatch.setattr(cli, "load_config", lambda **_: fake.config)
    monkeypatch.setattr("hotel_prices.sheets.SheetsClient", lambda config: fake)

    rc = cli.cmd_bootstrap(_Args())

    assert rc == 0
    assert fake.ensure_called
    assert "Created" in capsys.readouterr().out


def test_bootstrap_existing_tab_left_alone(monkeypatch, capsys):
    fake = FakeSheets(_config(), created=False)
    monkeypatch.setattr(cli, "load_config", lambda **_: fake.config)
    monkeypatch.setattr("hotel_prices.sheets.SheetsClient", lambda config: fake)

    rc = cli.cmd_bootstrap(_Args())

    assert rc == 0
    assert "already exists" in capsys.readouterr().out


def test_bootstrap_missing_config_returns_2(monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_config", lambda **_: Config())
    rc = cli.cmd_bootstrap(_Args())
    assert rc == 2
    assert "Configuration error" in capsys.readouterr().err


# --- doctor ---------------------------------------------------------------
class _FakeCreds:
    service_account_email = "svc@project.iam.gserviceaccount.com"

    @classmethod
    def from_service_account_file(cls, path, scopes=None):
        return cls()


def _patch_creds(monkeypatch):
    monkeypatch.setattr(
        "google.oauth2.service_account.Credentials", _FakeCreds
    )


def test_doctor_all_green(monkeypatch, capsys):
    fake = FakeSheets(_config(serpapi_api_key="key"), titles=["Queries", "Prices"])
    monkeypatch.setattr(cli, "load_config", lambda **_: fake.config)
    _patch_creds(monkeypatch)
    monkeypatch.setattr("hotel_prices.sheets.SheetsClient", lambda config: fake)

    rc = cli.cmd_doctor(_Args())

    out = capsys.readouterr().out
    assert rc == 0
    assert "svc@project.iam.gserviceaccount.com" in out
    assert "All set" in out


def test_doctor_missing_queries_tab(monkeypatch, capsys):
    fake = FakeSheets(_config(serpapi_api_key="key"), titles=["Sheet1"])
    monkeypatch.setattr(cli, "load_config", lambda **_: fake.config)
    _patch_creds(monkeypatch)
    monkeypatch.setattr("hotel_prices.sheets.SheetsClient", lambda config: fake)

    rc = cli.cmd_doctor(_Args())

    assert rc == 1
    assert "bootstrap" in capsys.readouterr().out


def test_doctor_missing_config_returns_2(monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_config", lambda **_: Config())
    rc = cli.cmd_doctor(_Args())
    assert rc == 2
    assert "config:" in capsys.readouterr().out
