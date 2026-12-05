# sec-filings-agent
AI research agent built with Claude Code that monitors SEC filings (10-Q, 10-K, 8-K) for a stock watchlist and delivers verified, analyst-style briefs daily.


## Setup

1. Install Python 3.11 or newer.
2. Create a virtual environment and install the dependencies:
   ```
   python -m venv .venv
   .venv\Scripts\activate        # Windows
   source .venv/bin/activate     # macOS/Linux
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in your values. `.env` is git-ignored.
4. Edit `watchlist.yaml` to choose which tickers to track.

## Project layout

```
watchlist.yaml          # tickers to track
src/                    # pipeline code (edgar, state, summarize, verify, deliver, main)
briefs/                 # saved briefs as markdown, one per filing
state/processed.json    # accession numbers already handled
tests/                  # one small test per module
```

## Features

### Pull filings from EDGAR (`src/edgar.py`)
Looks up a ticker's CIK, lists its 10-Q, 10-K and 8-K filings from the last 30 days,
and downloads each filing's main document as clean text. Every request sends the
`SEC_USER_AGENT` header and waits 0.2 seconds, so it stays under EDGAR's limit of
10 requests per second.

Try it:
```
python -m src.edgar AAPL        # last 30 days
python -m src.edgar AAPL 90     # last 90 days
```

### Skip filings already processed (`src/state.py`)
Every filing has a unique accession number. After a filing is briefed, its number
goes into `state/processed.json`, and later runs skip it. The daily GitHub Actions
run will commit this file, so the memory carries over from one day to the next.

Try it (run it twice; the second run finds nothing new):
```
python -m src.state AAPL demo_state.json
```
Passing a separate file keeps the real `state/processed.json` untouched.

### Write the brief with Claude (`src/summarize.py`)
Sends the filing to Claude (`claude-sonnet-5-5`) and saves a one-page brief to
`briefs/` in a fixed format: bottom line, what changed, new risks, a numbers table,
and a link to the source. For 10-Qs and 10-Ks it sends only the financial statements,
MD&A and risk factors; 8-Ks are short, so they're sent whole. The prompt tells Claude
to use only numbers that appear in the filing and never to estimate.

Try it (needs `ANTHROPIC_API_KEY` in `.env`; each run is one paid API call):
```
python -m src.summarize AAPL
```

## Running tests
```
python -m pytest
```
The tests use fake data, so they don't need internet access or API keys.
