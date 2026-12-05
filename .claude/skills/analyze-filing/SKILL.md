---
name: analyze-filing
description: Write a one-page analyst brief for any SEC filing (10-Q, 10-K or 8-K) in this project's brief format, with every number checked against the filing. Use when the user asks to analyze, summarize or brief a filing by hand, e.g. "/analyze-filing NVDA", "/analyze-filing MSFT 10-K", or with a sec.gov link.
argument-hint: <TICKER> [FORM] | <sec.gov filing link>
---

# Analyze a filing

Arguments: $ARGUMENTS

The arguments are one of:
- a ticker, e.g. `NVDA`: brief the latest 10-Q, 10-K or 8-K
- a ticker and form, e.g. `MSFT 10-K`: brief the latest filing of that form
- a sec.gov Archives link to a 10-Q, 10-K or 8-K

If there are no arguments, ask which filing to analyze.

## Steps

1. **Fetch the filing.** From the project root, run:
   ```
   .venv/Scripts/python.exe .claude/skills/analyze-filing/scripts/get_filing.py $ARGUMENTS
   ```
   (On macOS or Linux use `.venv/bin/python`.) It prints JSON with the ticker,
   form, filing date, sec.gov link, `text_file` (the filing's useful sections
   as plain text, saved in the project's gitignored `tmp/` folder) and
   `brief_file` (where to save the brief). If it fails, show the error and stop. Don't fetch the filing any other way: the script
   follows the project's EDGAR rules.

2. **Read the rules.** Read [brief-format.md](brief-format.md) in this folder.
   It is the brief format and the analysis rules, and the daily pipeline uses
   the same file. Follow it exactly.

3. **Read the filing.** Read all of `text_file`. It can be long: read it in
   parts until you reach the end. Don't write the brief from a partial read.

4. **Write the brief** following brief-format.md. Use the ticker, form, date
   and link from step 1 in the title and Source section.

5. **Check every number.** Before saving, search `text_file` for each number
   in the brief: amounts, percentages, dates, per-share figures. Remove or fix
   any number you can't find word for word, and don't replace it with an
   estimate. Check that each quote is word for word and under 15 words.

6. **Save and show.** Save the brief to `brief_file` and show it to the user.
   Then add one line saying how many numbers you checked and whether you
   removed or fixed any.

Do not change `state/processed.json`. A brief written by hand doesn't count as
processed by the daily pipeline.
