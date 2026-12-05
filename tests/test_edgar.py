"""Tests for src/edgar.py. They use fake data, so they never call EDGAR."""

from datetime import date

import pytest

from src import edgar


class FakeResponse:
    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data


def test_get_cik_pads_to_ten_digits(monkeypatch):
    fake_tickers = {"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}}
    monkeypatch.setattr(edgar, "_ticker_to_cik", {})
    monkeypatch.setattr(edgar, "_get", lambda url: FakeResponse(fake_tickers))

    assert edgar.get_cik("aapl") == "0000320193"


def test_get_cik_unknown_ticker_raises(monkeypatch):
    monkeypatch.setattr(edgar, "_ticker_to_cik", {"AAPL": 320193})

    with pytest.raises(ValueError):
        edgar.get_cik("NOTREAL")


def test_filter_filings_keeps_recent_wanted_forms():
    submissions = {"filings": {"recent": {
        "form":            ["8-K",        "4",          "10-Q",       "10-K"],
        "filingDate":      ["2026-11-20", "2026-11-21", "2026-11-10", "2026-09-01"],
        "accessionNumber": ["0000320193-26-000001", "0000320193-26-000002",
                            "0000320193-26-000003", "0000320193-26-000004"],
        "primaryDocument": ["a.htm", "b.xml", "c.htm", "d.htm"],
    }}}

    filings = edgar.filter_filings(submissions, "0000320193", days=30,
                                   today=date(2026, 12, 4))

    # Form 4 is the wrong type; the 10-K is older than 30 days.
    assert [f["form"] for f in filings] == ["8-K", "10-Q"]
    assert filings[0]["url"] == (
        "https://www.sec.gov/Archives/edgar/data/320193/000032019326000001/a.htm"
    )


def test_html_to_text_strips_tags_and_hidden_parts():
    html = """
    <html><head><style>p {color: red}</style></head><body>
      <ix:header>hidden xbrl data</ix:header>
      <p>Net sales&nbsp;increased   <b>8%</b></p>
      <p></p>
      <script>alert(1)</script>
    </body></html>
    """
    text = edgar.html_to_text(html)

    assert "Net sales increased" in text
    assert "8%" in text
    assert "hidden xbrl" not in text
    assert "alert" not in text
    assert "color: red" not in text


def test_html_to_text_keeps_words_and_table_rows_together():
    html = """
    <p><span>FINANCI</span><span>AL STATEMENTS</span></p>
    <table>
      <tr>
        <td><p>Revenue</p></td>
        <td><p>$</p></td>
        <td><p>92,279</p></td>
      </tr>
    </table>
    """
    lines = edgar.html_to_text(html).splitlines()

    assert lines == ["FINANCIAL STATEMENTS", "Revenue $ 92,279"]


def test_html_to_text_skips_xml_declaration_and_comments():
    # Some filings start with an XML declaration; it must not end up as text.
    html = """<?xml version='1.0' encoding='ASCII'?>
    <html><body><!-- page 1 --><p>Item 5.02 Departure of Directors</p></body></html>"""

    assert edgar.html_to_text(html) == "Item 5.02 Departure of Directors"
