# SEC Filings Research Agent

## What this project is
A Python tool that watches a list of stock tickers, pulls each company's new SEC filings (10-Q, 10-K, 8-K) from EDGAR, and writes a one-page analyst-style brief for each one. It runs on a daily schedule through GitHub Actions and sends the briefs by email.

This is a portfolio project. Keep the code simple and easy to read, so the owner can explain every part of it in an interview. Choose clear code over clever code.

## Stack
- Python 3.11+
- `requests` for EDGAR, `beautifulsoup4` to turn filing HTML into text
- `anthropic` SDK for the summaries (model: `claude-sonnet-5-5`)
- `python-dotenv` for local secrets
- GitHub Actions for the daily run
- Email via SMTP (Gmail app password)

## Project layout
```
watchlist.yaml          # tickers to track
src/
  edgar.py              # ticker -> CIK lookup, list new filings, download text
  summarize.py          # sends filing text to Claude, returns the brief
  verify.py             # checks the brief's numbers against the source text
  deliver.py            # formats and sends the email
  state.py              # remembers which filings were already processed
  main.py               # runs the whole pipeline
briefs/                 # saved briefs as markdown, one per filing
state/processed.json    # accession numbers already handled
tests/
.github/workflows/daily.yml
```

## EDGAR rules (must follow)
- Every request needs a `User-Agent` header with a name and email, for example `"Brian Research Agent brian@example.com"`. Read it from the `SEC_USER_AGENT` env var.
- Stay under 10 requests per second. Add a small sleep between calls.
- Ticker to CIK: `https://www.sec.gov/files/company_tickers.json`. Pad the CIK to 10 digits.
- Filing list: `https://data.sec.gov/submissions/CIK##########.json`
- Filing document: `https://www.sec.gov/Archives/edgar/data/{cik}/{accession_no_dashes}/{primary_document}`
- No API key needed. Never scrape any other site.

## Brief format (every brief follows this exactly)
```
# {TICKER} — {FORM} filed {DATE}
**Bottom line:** one sentence on what matters most.

## What changed
3–5 bullets: revenue, margins, guidance, cash, anything new versus last period.

## New or bigger risks
2–4 bullets. Quote the filing's own language in under 15 words where it matters.

## Numbers
| Metric | This period | Prior period | Change |

## Source
Link to the filing on sec.gov
```
- Keep each brief under 350 words.
- Every number in the brief must appear in the source filing. If a number can't be found, leave it out and don't estimate it.
- Write for an investor who reads quickly. No filler.

## Secrets
Read secrets from environment variables only: `ANTHROPIC_API_KEY`, `SEC_USER_AGENT`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_TO`. Never hard-code them or commit `.env`. Keep `.env` in `.gitignore`.

## Working rules for Claude Code
- Build one step of BUILD_PLAN.md at a time. Stop at the end of each step so the owner can test it.
- After writing code, explain in plain English what it does and why, in 3–5 sentences.
- Write a small test for each module in `tests/`.
- Handle errors: if one ticker fails, log it and keep going with the others.
- Long filings: send only the most useful sections (MD&A, risk factors, financial statements), and cut text to fit the model's context.
- Update README.md whenever a feature is added.
