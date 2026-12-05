"""Tests for src/main.py. EDGAR, Claude and email are all replaced with
fakes, so these tests are free and run offline."""

import pytest

from src import main, state


def filing(ticker, accession):
    return {"ticker": ticker, "form": "8-K", "filing_date": "2026-11-09",
            "accession": accession, "url": "https://www.sec.gov/x"}


@pytest.fixture
def fakes(monkeypatch):
    """Fake EDGAR with two good tickers and one broken one."""
    listings = {"AAPL": [filing("AAPL", "A-1")], "MSFT": [filing("MSFT", "M-1")]}
    emailed = []

    def list_recent_filings(ticker, days):
        if ticker == "BROKEN":
            raise ConnectionError("EDGAR is down")
        return listings[ticker]

    monkeypatch.setattr(main.edgar, "list_recent_filings", list_recent_filings)
    monkeypatch.setattr(main, "process_filing", lambda f: f"# {f['ticker']} brief")
    monkeypatch.setattr(main.deliver, "deliver",
                        lambda briefs, dry_run=False: emailed.append((briefs, dry_run)))
    return emailed


def test_one_failing_ticker_doesnt_stop_the_others(fakes, tmp_path):
    state_file = tmp_path / "processed.json"

    failures = main.run(["AAPL", "BROKEN", "MSFT"], state_file=state_file)

    assert failures == 1
    briefs, _ = fakes[0]
    assert [b for _, b in briefs] == ["# AAPL brief", "# MSFT brief"]
    assert state.load_processed(state_file) == {"A-1", "M-1"}


def test_second_run_emails_nothing_new(fakes, tmp_path):
    state_file = tmp_path / "processed.json"
    main.run(["AAPL"], state_file=state_file)
    main.run(["AAPL"], state_file=state_file)

    assert fakes[1][0] == []  # second run: no new briefs, so deliver sends nothing


def test_failed_filing_is_retried_next_run(fakes, monkeypatch, tmp_path):
    state_file = tmp_path / "processed.json"

    def broken(f):
        raise RuntimeError("Claude timed out")
    monkeypatch.setattr(main, "process_filing", broken)

    assert main.run(["AAPL"], state_file=state_file) == 1
    assert state.load_processed(state_file) == set()  # not marked, so retried


def test_dry_run_does_not_update_state(fakes, tmp_path):
    state_file = tmp_path / "processed.json"

    main.run(["AAPL"], dry_run=True, state_file=state_file)

    assert fakes[0][1] is True  # deliver was told it's a dry run
    assert not state_file.exists()


def test_load_watchlist(tmp_path):
    path = tmp_path / "watchlist.yaml"
    path.write_text("tickers:\n  - aapl\n  - MSFT\n", encoding="utf-8")

    assert main.load_watchlist(path) == ["AAPL", "MSFT"]
