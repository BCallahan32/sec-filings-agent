"""Turn a filing's text into a one-page brief using Claude, and save it.

Flow: pick the useful sections of the filing -> send them to Claude with the
brief format from CLAUDE.md -> save the brief to briefs/ as markdown.
"""

import re
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()

MODEL = "claude-sonnet-5-5"
BRIEFS_DIR = Path("briefs")

# Sections worth reading in a 10-Q / 10-K, found by their "Item N." heading.
SECTIONS = {
    "Financial statements": r"financial\s+statements",
    "MD&A": r"management.s\s+discussion",
    "Risk factors": r"risk\s+factors",
}
# A heading line looks like "ITEM 2. MANAGEMENT'S DISCUSSION ...".
HEADING = re.compile(r"(?im)^item\s+\d+[a-z]?\.\s+(.*)$")

# Upper limits so one huge filing can't run up the bill. About 4 characters
# per token, so the whole filing is capped near 75,000 tokens.
MAX_CHARS_PER_SECTION = 100_000
MAX_TOTAL_CHARS = 300_000

SYSTEM_PROMPT = """You are an equity research analyst. You write one-page briefs on SEC filings for an investor who reads quickly.

Follow this format exactly, in markdown:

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

Rules:
- Keep the brief under 350 words.
- Every number you write must appear in the filing text you are given. If you can't find a number, leave it out. Never estimate or calculate a number that isn't in the filing.
- In the Numbers table, if the filing gives no prior-period figure or change, write "—" in that cell.
- An 8-K reports an event, not a full quarter. For an 8-K, "What changed" covers what the event changes for the company, and the Numbers table lists the key figures of the event.
- No filler, no investment advice, no text before or after the brief."""


def extract_sections(text):
    """Return the useful sections of a 10-Q / 10-K, or the whole text if none.

    Each heading appears twice: once in the table of contents (a short span)
    and once where the real section starts (a long span). For each section we
    keep the longest span, which is the real one.
    """
    headings = list(HEADING.finditer(text))
    parts = []
    for name, pattern in SECTIONS.items():
        best = ""
        for i, heading in enumerate(headings):
            if not re.match(pattern, heading.group(1), re.IGNORECASE):
                continue
            end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
            span = text[heading.start():end]
            if len(span) > len(best):
                best = span
        if best:
            if len(best) > MAX_CHARS_PER_SECTION:
                print(f"  note: {name} cut from {len(best):,} to "
                      f"{MAX_CHARS_PER_SECTION:,} characters")
                best = best[:MAX_CHARS_PER_SECTION]
            parts.append(f"=== {name} ===\n{best}")

    if not parts:
        return text  # 8-Ks and other short filings: send everything
    return "\n\n".join(parts)


def prepare_text(text):
    """Pick the useful sections and keep the total under MAX_TOTAL_CHARS."""
    selected = extract_sections(text)
    if len(selected) > MAX_TOTAL_CHARS:
        print(f"  note: filing text cut from {len(selected):,} to "
              f"{MAX_TOTAL_CHARS:,} characters")
        selected = selected[:MAX_TOTAL_CHARS]
    return selected


def build_user_message(filing, text):
    return (
        f"Ticker: {filing['ticker']}\n"
        f"Form: {filing['form']}\n"
        f"Filed: {filing['filing_date']}\n"
        f"Link: {filing['url']}\n\n"
        f"<filing>\n{text}\n</filing>\n\n"
        "Write the brief."
    )


def summarize_filing(filing, text, client=None):
    """Send the filing to Claude and return the brief as markdown."""
    client = client or anthropic.Anthropic()  # reads ANTHROPIC_API_KEY

    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user",
                   "content": build_user_message(filing, prepare_text(text))}],
        # If Claude's safety checks decline the request, the API retries it
        # on a fallback model inside the same call.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )

    if response.stop_reason == "refusal":
        raise RuntimeError(f"Claude declined to summarize {filing['accession']}")
    if response.stop_reason == "max_tokens":
        raise RuntimeError(f"Brief for {filing['accession']} was cut off")

    # The response is a list of blocks; the brief is in the text block(s).
    return "".join(b.text for b in response.content if b.type == "text").strip()


def save_brief(filing, brief, folder=BRIEFS_DIR):
    """Save the brief as briefs/AAPL_8-K_2026-11-09_<accession>.md."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{filing['ticker']}_{filing['form']}_{filing['filing_date']}_{filing['accession']}.md"
    path = folder / name
    path.write_text(brief + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    # Usage: python -m src.summarize AAPL [days]
    # Briefs the most recent filing. Doesn't touch state/processed.json.
    from src import edgar

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ticker = sys.argv[1] if len(sys.argv) > 1 else "AAPL"
    days = int(sys.argv[2]) if len(sys.argv) > 2 else 30

    filings = edgar.list_recent_filings(ticker, days=days)
    if not filings:
        sys.exit(f"No 10-Q, 10-K or 8-K filings for {ticker} in the last {days} days.")

    filing = filings[0]
    print(f"Summarizing {ticker} {filing['form']} filed {filing['filing_date']}...")
    brief = summarize_filing(filing, edgar.download_filing_text(filing))
    path = save_brief(filing, brief)
    print(f"Saved to {path}\n")
    print(brief)
