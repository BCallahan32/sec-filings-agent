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

### Claude Code skill: `/analyze-filing`
A [Claude Code skill](https://code.claude.com/docs/en/skills) for writing a brief by hand
on any 10-Q, 10-K or 8-K, including companies that aren't on the watchlist. Open
Claude Code in this folder and type:
```
/analyze-filing NVDA                 # latest 10-Q, 10-K or 8-K
/analyze-filing MSFT 10-K            # latest filing of that form
/analyze-filing https://www.sec.gov/Archives/edgar/data/...   # a specific filing
```
Claude fetches the filing through `src/edgar.py`, so the same EDGAR rules apply. It
writes the brief, searches the filing for every number and quote in it before saving,
and saves the brief to `briefs/`. Hand-written briefs don't touch `state/processed.json`.

The skill lives in `.claude/skills/analyze-filing/`:
- `SKILL.md`: the step-by-step instructions Claude follows
- `brief-format.md`: the brief format and analysis rules. **The daily pipeline
  (`src/summarize.py`) uses this same file as its prompt**, so the hand-run skill and
  the automated briefs always follow the same rules. To change the format, edit this one file.
- `scripts/get_filing.py`: fetches the filing and saves its useful sections as text in
  `tmp/`, a gitignored folder inside the project

### Verifier subagent: every number checked against the filing (`src/verify.py`)
Language models can make up numbers, and in finance that's the worst possible mistake.
So every brief is checked in two layers:
1. **Code check (free, exact):** pull every number out of the brief and search the
   filing text for it. If all are found, the brief passes with no extra API call.
2. **Verifier subagent (only when something is missing):** a second Claude call fixes
   each missing number to the filing's exact figure, or removes it if the filing doesn't
   support it. The code check then runs again on its answer, and anything still missing
   is flagged with a warning at the top of the brief.

The verifier's instructions live in `.claude/agents/filing-verifier.md`, a
[Claude Code subagent](https://code.claude.com/docs/en/sub-agents). `src/verify.py` uses
the same file as its prompt, so the check is identical whether it runs in the pipeline
or by hand.

Try it:
```
python -m src.verify briefs/NVDA_10-Q_2026-08-26_0001045810-26-000075.md
```
Or, in Claude Code: *"Use the filing-verifier subagent to verify briefs/NVDA_10-Q_....md"*.

**Demo:** I planted three fake numbers in the NVDA brief: a wrong revenue figure
($98.7 billion), a wrong net income ($61,240 million), and a made-up guidance bullet
($104.5 billion). The code check flagged all three. The verifier fixed the first two to
the filing's figures ($96.2 billion and $59,688 million) and deleted the made-up bullet,
and the result matched the original brief exactly.

### Daily email and the full pipeline (`src/deliver.py`, `src/main.py`)
`src/main.py` runs everything once. For each ticker in `watchlist.yaml` it lists recent
filings, skips ones already processed, then downloads, summarizes, verifies and saves each
new one. At the end it sends **one** email with all the new briefs, and no email if
nothing is new. Emails go through Gmail SMTP as plain text plus HTML, so the numbers
tables show as real tables.

```
python -m src.main --dry-run   # write briefs, but send no email and don't update state
python -m src.main             # the real run
```

How it handles problems:
- **One ticker or filing fails:** it's logged, and the run carries on with the others.
  The run exits with code 1 so the failure shows up in GitHub Actions.
- **A filing fails:** it isn't marked as processed, so the next run tries it again.
- **The email fails to send:** state isn't updated, so tomorrow's run re-sends those
  briefs. A brief is never marked as delivered when it wasn't.

Email settings in `.env`: `SMTP_USER` (the Gmail address that sends), `SMTP_PASSWORD`
(a [Gmail app password](https://myaccount.google.com/apppasswords), not your normal
password), and `EMAIL_TO` (recipients, comma-separated).

## Running tests
```
python -m pytest
```
The tests use fake data, so they don't need internet access or API keys.
