"""Tests for src/summarize.py. A fake Claude client is used, so these tests
make no API calls and cost nothing."""

from types import SimpleNamespace

from src import summarize

FILING = {
    "ticker": "AAPL",
    "form": "10-Q",
    "filing_date": "2026-11-01",
    "accession": "0000320193-26-000001",
    "url": "https://www.sec.gov/Archives/edgar/data/320193/x/a.htm",
}

TEN_Q = """Table of Contents
Item 1. Financial Statements 3
Item 2. Management's Discussion and Analysis 20
Item 1A. Risk Factors 40
ITEM 1. FINANCIAL STATEMENTS
Revenue $ 100 $ 90
ITEM 2. MANAGEMENT'S DISCUSSION AND ANALYSIS
Revenue grew 11% on strong demand.
ITEM 3. QUANTITATIVE AND QUALITATIVE DISCLOSURES ABOUT MARKET RISK
Boring market risk text.
ITEM 1A. RISK FACTORS
Supply chain disruption could hurt results.
ITEM 6. EXHIBITS
Exhibit list."""


def test_extract_sections_picks_real_sections_not_table_of_contents():
    text = summarize.extract_sections(TEN_Q)

    assert "Revenue $ 100 $ 90" in text
    assert "Revenue grew 11%" in text
    assert "Supply chain disruption" in text
    assert "Boring market risk" not in text  # section we don't need
    assert "Exhibit list" not in text


def test_extract_sections_returns_everything_for_an_8k():
    text = "Item 8.01 Other Events.\nApple sold notes."
    assert summarize.extract_sections(text) == text


def test_prepare_text_caps_length(monkeypatch):
    monkeypatch.setattr(summarize, "MAX_TOTAL_CHARS", 10)
    assert len(summarize.prepare_text("x" * 50)) == 10


def test_summarize_filing_returns_brief_text():
    class FakeMessages:
        def create(self, **kwargs):
            self.kwargs = kwargs
            return SimpleNamespace(
                stop_reason="end_turn",
                content=[SimpleNamespace(type="thinking", thinking=""),
                         SimpleNamespace(type="text", text="# AAPL — 10-Q brief\n")],
            )

    fake = FakeMessages()
    client = SimpleNamespace(beta=SimpleNamespace(messages=fake))

    brief = summarize.summarize_filing(FILING, TEN_Q, client=client)

    assert brief == "# AAPL — 10-Q brief"
    assert fake.kwargs["model"] == "claude-sonnet-5-5"
    assert "Ticker: AAPL" in fake.kwargs["messages"][0]["content"]


def test_save_brief_names_file_by_ticker_form_date(tmp_path):
    path = summarize.save_brief(FILING, "# brief", folder=tmp_path)

    assert path.name == "AAPL_10-Q_2026-11-01_0000320193-26-000001.md"
    assert path.read_text(encoding="utf-8") == "# brief\n"


def test_rules_come_from_the_analyze_filing_skill():
    # The pipeline and the hand-run skill share one copy of the brief format.
    assert summarize.FORMAT_FILE.name == "brief-format.md"
    assert "## New or bigger risks" in summarize.SYSTEM_PROMPT
    assert "Never estimate" in summarize.SYSTEM_PROMPT
