"""Run the whole pipeline once:

    for each ticker in watchlist.yaml:
        list recent filings -> skip ones already processed ->
        download -> summarize -> verify -> save brief
    then send one email with all new briefs, and remember what was processed.

If one ticker or one filing fails, it's logged and the run carries on.

Usage:
    python -m src.main             # full run: writes briefs, emails, updates state
    python -m src.main --dry-run   # writes briefs but sends no email and
                                   # doesn't update state/processed.json
"""

import logging
import sys
from pathlib import Path

import yaml

from src import deliver, edgar, state, summarize, verify

WATCHLIST = Path("watchlist.yaml")
LOOKBACK_DAYS = 30

log = logging.getLogger("sec-agent")


def load_watchlist(path=WATCHLIST):
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return [t.strip().upper() for t in data.get("tickers") or []]


def process_filing(filing):
    """Download, summarize, verify and save one filing. Returns the brief."""
    text = edgar.download_filing_text(filing)
    brief = summarize.summarize_filing(filing, text)

    result = verify.verify_brief(brief, text)
    if result.flagged:
        log.info("  verifier fixed: %s", ", ".join(result.flagged))
    if not result.passed:
        log.warning("  still unverified (flagged in brief): %s",
                    ", ".join(result.unresolved))

    path = summarize.save_brief(filing, result.brief)
    log.info("  saved %s (%d numbers checked)", path, result.checked)
    return result.brief


def run(tickers, dry_run=False, state_file=state.STATE_FILE):
    """Run the pipeline. Returns the number of failures."""
    processed = state.load_processed(state_file)
    new_briefs = []   # (filing, brief) pairs for the email
    done = []         # filings to mark as processed once the email is sent
    failures = 0

    for ticker in tickers:
        try:
            filings = edgar.list_recent_filings(ticker, days=LOOKBACK_DAYS)
        except Exception:
            log.exception("%s: couldn't list filings, skipping this ticker", ticker)
            failures += 1
            continue

        new = state.filter_new(filings, processed)
        log.info("%s: %d recent filing(s), %d new", ticker, len(filings), len(new))

        for filing in new:
            log.info("%s %s filed %s", ticker, filing["form"], filing["filing_date"])
            try:
                brief = process_filing(filing)
            except Exception:
                # Not marked as processed, so the next run tries it again.
                log.exception("  failed, will retry next run")
                failures += 1
                continue
            new_briefs.append((filing, brief))
            done.append(filing)

    deliver.deliver(new_briefs, dry_run=dry_run)

    # Remember these filings only after the email went out. If sending fails,
    # the exception stops the run here and they're retried tomorrow.
    if not dry_run:
        state.mark_processed(done, processed)
        state.save_processed(processed, state_file)

    log.info("Done: %d new brief(s), %d failure(s)%s", len(new_briefs), failures,
             " (dry run: no email, state not updated)" if dry_run else "")
    return failures


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    dry_run = "--dry-run" in sys.argv

    failures = run(load_watchlist(), dry_run=dry_run)
    # A non-zero exit code makes a failure visible in GitHub Actions.
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
