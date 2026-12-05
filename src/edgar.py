"""Talk to SEC EDGAR: find a company's CIK, list its recent filings, and
download a filing as clean text.

EDGAR rules we follow (see CLAUDE.md):
- every request sends a User-Agent with a name and email (SEC_USER_AGENT)
- we sleep between requests to stay well under 10 requests per second
- we only call sec.gov URLs
"""

import os
import re
import sys
import time
from datetime import date, timedelta

import requests
from bs4 import BeautifulSoup, NavigableString
from dotenv import load_dotenv

load_dotenv()

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{document}"

FORMS_WE_WANT = ("10-Q", "10-K", "8-K")
SECONDS_BETWEEN_REQUESTS = 0.2  # at most 5 requests per second

# Filled the first time get_cik() runs, so we download the ticker list once.
_ticker_to_cik = {}


def _get(url):
    """GET a sec.gov URL with the required User-Agent, politely spaced out."""
    user_agent = os.environ.get("SEC_USER_AGENT")
    if not user_agent:
        raise RuntimeError("SEC_USER_AGENT is not set. Add it to your .env file.")

    time.sleep(SECONDS_BETWEEN_REQUESTS)
    response = requests.get(url, headers={"User-Agent": user_agent}, timeout=30)
    response.raise_for_status()  # turn 403/404/500 into an exception
    return response


def get_cik(ticker):
    """Return the 10-digit CIK for a ticker, e.g. 'AAPL' -> '0000320193'."""
    if not _ticker_to_cik:
        # The file looks like {"0": {"cik_str": 320193, "ticker": "AAPL", ...}, ...}
        for company in _get(TICKERS_URL).json().values():
            _ticker_to_cik[company["ticker"].upper()] = company["cik_str"]

    cik = _ticker_to_cik.get(ticker.upper())
    if cik is None:
        raise ValueError(f"Ticker not found on EDGAR: {ticker}")
    return str(cik).zfill(10)


def filter_filings(submissions, cik, days=30, today=None):
    """Pick the 10-Q, 10-K and 8-K filings from the last `days` days.

    `submissions` is the JSON from the EDGAR submissions API. Its recent
    filings are stored as parallel lists: item i of "form", "filingDate",
    "accessionNumber" and "primaryDocument" all describe the same filing.
    """
    today = today or date.today()
    cutoff = today - timedelta(days=days)
    recent = submissions["filings"]["recent"]

    filings = []
    for i in range(len(recent["form"])):
        form = recent["form"][i]
        filed = date.fromisoformat(recent["filingDate"][i])
        if form not in FORMS_WE_WANT or filed < cutoff:
            continue

        accession = recent["accessionNumber"][i]  # like 0000320193-25-000079
        document = recent["primaryDocument"][i]
        filings.append({
            "form": form,
            "filing_date": recent["filingDate"][i],
            "accession": accession,
            "primary_document": document,
            "url": ARCHIVE_URL.format(
                cik=int(cik),  # the archive path uses the CIK without zeros
                accession=accession.replace("-", ""),
                document=document,
            ),
        })
    return filings


def list_recent_filings(ticker, days=30):
    """Return the ticker's 10-Q/10-K/8-K filings from the last `days` days."""
    cik = get_cik(ticker)
    submissions = _get(SUBMISSIONS_URL.format(cik=cik)).json()
    filings = filter_filings(submissions, cik, days=days)
    for filing in filings:
        filing["ticker"] = ticker.upper()
    return filings


def html_to_text(html):
    """Turn filing HTML into readable plain text."""
    soup = BeautifulSoup(html, "html.parser")

    # Drop parts a reader never sees: scripts, styles, and the hidden
    # inline-XBRL header that holds machine-readable tags.
    for tag in soup(["script", "style", "ix:header"]):
        tag.decompose()

    # Line breaks in the HTML source mean nothing on the page, so first turn
    # every run of whitespace (including non-breaking spaces) into one space.
    # Only touch ordinary text: special pieces like the <?xml ...?> declaration
    # or <!-- comments --> are left alone, so get_text() still skips them.
    for piece in soup.find_all(string=True):
        if type(piece) is NavigableString:
            piece.replace_with(re.sub(r"\s+", " ", piece))

    # Then start a new line after each block element (paragraph, table row...).
    # We don't break after every tag: filings wrap parts of a word in <span>s
    # for styling, and that would split words like "FINANCI / AL".
    for tag in soup.find_all(["p", "div", "tr", "br", "li", "table",
                              "h1", "h2", "h3", "h4", "h5", "h6"]):
        inside_cell = tag.name != "tr" and tag.find_parent(["td", "th"])
        tag.append(" " if inside_cell else "\n")  # keep a table row on one line
    for cell in soup.find_all(["td", "th"]):
        cell.append(" ")

    text = soup.get_text()
    lines = [re.sub(r" +", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def download_filing_text(filing):
    """Download a filing's primary document and return it as clean text."""
    return html_to_text(_get(filing["url"]).text)


if __name__ == "__main__":
    # Usage: python -m src.edgar AAPL [days]
    # Filings use symbols like ☐ that the Windows console can't show by default.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    ticker = sys.argv[1] if len(sys.argv) > 1 else "AAPL"
    days = int(sys.argv[2]) if len(sys.argv) > 2 else 30

    filings = list_recent_filings(ticker, days=days)
    print(f"{ticker}: {len(filings)} filing(s) in the last {days} days")
    for f in filings:
        print(f"  {f['filing_date']}  {f['form']:5}  {f['accession']}  {f['url']}")

    if filings:
        first = filings[0]
        text = download_filing_text(first)
        print(f"\n--- Preview of {first['form']} filed {first['filing_date']} "
              f"({len(text):,} characters) ---\n")
        print(text[:3000])
