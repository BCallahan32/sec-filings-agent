"""Check that every number in a brief appears in the source filing.

Two layers:
1. A plain-code check (free, exact): pull every number out of the brief and
   search the filing text for it.
2. Only if some numbers are missing: the filing-verifier subagent (a second
   Claude call) fixes or removes them. Its instructions live in
   .claude/agents/filing-verifier.md, the same file you can run in Claude Code.

After the subagent answers, the plain-code check runs again. Anything still
missing is flagged at the top of the brief, so a mistake by the verifier
can't slip through either.
"""

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from src import summarize

AGENT_FILE = (Path(__file__).resolve().parent.parent
              / ".claude" / "agents" / "filing-verifier.md")

# A number: digits, optional thousands commas, optional decimals. "$" and "%"
# signs are left out on purpose, since the filing may format them differently.
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


@dataclass
class VerifyResult:
    brief: str                                     # the brief to keep
    checked: int                                   # how many numbers were checked
    flagged: list = field(default_factory=list)    # not found on the first check
    report: str = ""                               # what the verifier changed
    unresolved: list = field(default_factory=list) # still not found at the end

    @property
    def passed(self):
        return not self.unresolved


def load_agent_prompt(path=AGENT_FILE):
    """Return the subagent's instructions, without its YAML header."""
    text = Path(path).read_text(encoding="utf-8")
    return text.split("---", 2)[2].strip()  # header sits between the first two ---


def numbers_in_brief(brief):
    """Every number in the brief, except in the title and the Source link.

    The title's date comes from EDGAR's filing list, not the filing text.
    """
    body = brief.strip().split("\n", 1)[-1]  # drop the title line
    body = body.split("## Source")[0]        # drop the link at the end
    numbers = {m.group(0).rstrip(",") for m in NUMBER.finditer(body)}
    return sorted(numbers)


def appears_in(number, source):
    """True if the number is in the source as a whole number, not part of
    a longer one ("1,000" must not match inside "11,000" or "1,000.5")."""
    pattern = r"(?<![\d.,])" + re.escape(number) + r"(?![\d]|[.,]\d)"
    return re.search(pattern, source) is not None


def find_missing(brief, source):
    return [n for n in numbers_in_brief(brief) if not appears_in(n, source)]


def ask_verifier(brief, source, missing, client=None):
    """Ask the filing-verifier subagent to fix the brief. Returns (report, brief)."""
    message = (
        "Numbers the automatic check couldn't find in the filing: "
        + ", ".join(missing)
        + f"\n\n<brief_to_check>\n{brief}\n</brief_to_check>\n\n"
        + f"<filing>\n{summarize.prepare_text(source)}\n</filing>"
    )
    reply = summarize.ask_claude(load_agent_prompt(), message, client)

    report = re.search(r"<report>(.*?)</report>", reply, re.DOTALL)
    fixed = re.search(r"<brief>(.*?)</brief>", reply, re.DOTALL)
    if not fixed:
        raise RuntimeError("The verifier's reply had no <brief> section")
    return (report.group(1).strip() if report else ""), fixed.group(1).strip()


def add_warning(brief, numbers):
    """Put a visible warning under the title listing numbers we couldn't verify."""
    title, _, rest = brief.partition("\n")
    warning = ("> ⚠️ **Unverified:** these numbers weren't found in the filing: "
               + ", ".join(numbers))
    return f"{title}\n{warning}\n{rest}"


def verify_brief(brief, source, client=None):
    """Check a brief against its filing text and return a VerifyResult."""
    checked = len(numbers_in_brief(brief))
    missing = find_missing(brief, source)
    if not missing:
        return VerifyResult(brief, checked)  # all found: no API call needed

    report, fixed = ask_verifier(brief, source, missing, client)
    still_missing = find_missing(fixed, source)
    if still_missing:
        fixed = add_warning(fixed, still_missing)
    return VerifyResult(fixed, checked, missing, report, still_missing)


if __name__ == "__main__":
    # Usage: python -m src.verify briefs/SOME_BRIEF.md
    # Downloads the filing linked in the brief's Source section, verifies the
    # brief, and saves the corrected version over the file if anything changed.
    from src import edgar

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) < 2:
        sys.exit("Usage: python -m src.verify briefs/SOME_BRIEF.md")
    path = Path(sys.argv[1])
    brief = path.read_text(encoding="utf-8")

    links = re.findall(r"https://www\.sec\.gov/Archives/\S+", brief)
    if not links:
        sys.exit("No sec.gov filing link found in the brief's Source section.")
    source = edgar.download_filing_text({"url": links[-1]})

    result = verify_brief(brief, source)
    print(f"Checked {result.checked} numbers in {path.name}.")
    if not result.flagged:
        print("All numbers found in the filing. No changes.")
        sys.exit(0)

    print(f"Not found on first check: {', '.join(result.flagged)}")
    print(f"\nVerifier report:\n{result.report}\n")
    print("PASSED after fixes." if result.passed
          else f"FLAGGED, still unverified: {', '.join(result.unresolved)}")
    path.write_text(result.brief + "\n", encoding="utf-8")
    print(f"Saved corrected brief to {path}\n")
    print(result.brief)
