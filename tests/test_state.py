"""Tests for src/state.py. They use pytest's tmp_path, so the real
state/processed.json is never touched."""

from src import state


def test_missing_file_means_nothing_processed(tmp_path):
    assert state.load_processed(tmp_path / "nope.json") == set()


def test_save_then_load_round_trip(tmp_path):
    path = tmp_path / "processed.json"
    state.save_processed({"0000320193-26-000002", "0000320193-26-000001"}, path)

    assert state.load_processed(path) == {"0000320193-26-000001",
                                          "0000320193-26-000002"}


def test_second_run_finds_nothing_new(tmp_path):
    path = tmp_path / "processed.json"
    filings = [{"accession": "A-1"}, {"accession": "A-2"}]

    # First run: everything is new.
    processed = state.load_processed(path)
    new = state.filter_new(filings, processed)
    assert len(new) == 2
    state.mark_processed(new, processed)
    state.save_processed(processed, path)

    # Second run: same filings come back from EDGAR, but none are new.
    processed = state.load_processed(path)
    assert state.filter_new(filings, processed) == []


def test_only_unseen_filings_are_new():
    filings = [{"accession": "A-1"}, {"accession": "A-2"}]
    assert state.filter_new(filings, {"A-1"}) == [{"accession": "A-2"}]
