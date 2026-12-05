"""Remember which filings were already processed, so each one is briefed once.

Every SEC filing has a unique accession number (like 0001140361-26-042798).
We keep a list of the ones we've handled in state/processed.json. The daily
GitHub Actions run commits that file, so the memory survives between runs.
"""

import json
import sys
from pathlib import Path

STATE_FILE = Path("state/processed.json")


def load_processed(path=STATE_FILE):
    """Return the set of accession numbers already processed."""
    path = Path(path)
    if not path.exists():
        return set()  # first run: nothing processed yet
    return set(json.loads(path.read_text(encoding="utf-8")))


def save_processed(processed, path=STATE_FILE):
    """Write the accession numbers to disk, sorted so git diffs stay readable."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sorted(processed), indent=2) + "\n", encoding="utf-8")


def filter_new(filings, processed):
    """Keep only the filings whose accession number we haven't seen."""
    return [f for f in filings if f["accession"] not in processed]


def mark_processed(filings, processed):
    """Add these filings' accession numbers to the processed set."""
    for filing in filings:
        processed.add(filing["accession"])


if __name__ == "__main__":
    # Demo: python -m src.state AAPL [state_file]
    # Lists recent filings, shows which are new, then marks them as processed.
    # Run it twice: the second run should find nothing new.
    from src import edgar

    ticker = sys.argv[1] if len(sys.argv) > 1 else "AAPL"
    state_file = sys.argv[2] if len(sys.argv) > 2 else STATE_FILE

    processed = load_processed(state_file)
    filings = edgar.list_recent_filings(ticker)
    new = filter_new(filings, processed)

    print(f"{ticker}: {len(filings)} recent filing(s), {len(new)} new")
    for f in new:
        print(f"  NEW  {f['filing_date']}  {f['form']:5}  {f['accession']}")

    mark_processed(new, processed)
    save_processed(processed, state_file)
    print(f"State saved to {state_file} ({len(processed)} accession number(s))")
