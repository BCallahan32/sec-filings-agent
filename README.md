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
