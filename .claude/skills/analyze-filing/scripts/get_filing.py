"""Fetch one SEC filing as clean text for the analyze-filing skill.

Usage (run from the project root):
    python .claude/skills/analyze-filing/scripts/get_filing.py AAPL          # latest 10-Q/10-K/8-K
    python .claude/skills/analyze-filing/scripts/get_filing.py MSFT 10-K     # latest 10-K
    python .claude/skills/analyze-filing/scripts/get_filing.py https://www.sec.gov/Archives/edgar/data/...

It saves the useful sections of the filing to tmp/ (gitignored) and prints the
filing's details as JSON, including where to save the brief. It reuses
src/edgar.py, so it follows the same EDGAR rules as the daily pipeline.
"""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]
# Downloaded filings go here: inside the project, and ignored by git.
TMP_DIR = PROJECT_ROOT / "tmp"

# Make "from src import ..." work when this script is run directly.
sys.path.insert(0, str(PROJECT_ROOT))

from src import edgar, summarize  # noqa: E402

LOOKBACK_DAYS = 3650  # far enough back to find any 10-Q/10-K/8-K in "recent"


def find_by_ticker(ticker, form=None):
    try:
        filings = edgar.list_recent_filings(ticker, days=LOOKBACK_DAYS)
    except ValueError as error:  # unknown ticker
        sys.exit(str(error))
    if form:
        filings = [f for f in filings if f["form"] == form.upper()]
    if not filings:
        sys.exit(f"No {form or '10-Q/10-K/8-K'} filing found for {ticker}.")
    return filings[0]  # EDGAR lists the newest first


def find_by_url(url):
    # .../Archives/edgar/data/{cik}/{accession_no_dashes}/{document}
    parts = url.split("/")
    if "www.sec.gov" not in url or len(parts) < 9:
        sys.exit("Give a sec.gov Archives link, a ticker, or a ticker and form.")
    cik, accession = parts[6].zfill(10), parts[7]

    submissions = edgar._get(edgar.SUBMISSIONS_URL.format(cik=cik)).json()
    for filing in edgar.filter_filings(submissions, cik, days=LOOKBACK_DAYS):
        if filing["accession"].replace("-", "") == accession:
            filing["ticker"] = (submissions.get("tickers") or ["UNKNOWN"])[0]
            return filing
    sys.exit("That link isn't a 10-Q, 10-K or 8-K in the company's recent filings.")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    arg = sys.argv[1]
    if arg.startswith("http"):
        filing = find_by_url(arg)
    else:
        filing = find_by_ticker(arg, sys.argv[2] if len(sys.argv) > 2 else None)

    text = summarize.prepare_text(edgar.download_filing_text(filing))
    TMP_DIR.mkdir(exist_ok=True)
    text_path = TMP_DIR / f"filing_{filing['accession']}.txt"
    text_path.write_text(text, encoding="utf-8")

    brief_name = (f"{filing['ticker']}_{filing['form']}_"
                  f"{filing['filing_date']}_{filing['accession']}.md")
    print(json.dumps({
        "ticker": filing["ticker"],
        "form": filing["form"],
        "filing_date": filing["filing_date"],
        "accession": filing["accession"],
        "url": filing["url"],
        "text_file": text_path.relative_to(PROJECT_ROOT).as_posix(),
        "text_characters": len(text),
        "brief_file": f"briefs/{brief_name}",
    }, indent=2))


if __name__ == "__main__":
    main()
