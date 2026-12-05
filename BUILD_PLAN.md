# Build Plan: SEC Filings Research Agent

Each step is something you tell Claude Code to do. Test the result before you move on. Expect about 2–3 weekends in total.

## Step 0 — Setup (30 min)
1. Create a GitHub repo called `sec-filings-agent` and clone it.
2. Put `CLAUDE.md` and this file in the root folder.
3. Get an Anthropic API key at console.anthropic.com and add a few dollars of credit. Daily runs on a small watchlist should cost very little.
4. Create `.env` with `ANTHROPIC_API_KEY` and `SEC_USER_AGENT`.
5. Open Claude Code in the folder and run `/init` so it reads the project.

**Prompt:** "Set up the project structure from CLAUDE.md with requirements.txt, .gitignore, and an empty watchlist.yaml with AAPL, MSFT, and NVDA."

## Step 1 — Pull filings from EDGAR (1–2 hrs)
**Prompt:** "Build src/edgar.py: look up the CIK for a ticker, list filings of type 10-Q, 10-K, and 8-K from the last 30 days, and download the primary document as clean text. Follow the EDGAR rules in CLAUDE.md. Add a test."

**Check:** Run it for AAPL and read the text it prints. Does it look like the real filing?

## Step 2 — Track what's already processed (30 min)
**Prompt:** "Build src/state.py so filings already processed (by accession number) are skipped on the next run."

**Check:** Run it twice. The second run should find nothing new.

## Step 3 — Write the brief (1–2 hrs)
**Prompt:** "Build src/summarize.py: send the important sections of the filing to Claude and return a brief in the exact format from CLAUDE.md. Save each brief to briefs/."

**Check:** Open a brief next to the real filing. Is it accurate? Is it useful?

## Step 4 — Make a custom skill (1 hr) ⭐ course concept
**Prompt:** "Create a Claude Code skill called analyze-filing that holds the brief format and analysis rules, so I can also run it by hand on any filing."

**Why:** It shows you know skills. Put it in the README.

## Step 5 — Verifier subagent (1–2 hrs) ⭐ course concept
**Prompt:** "Create a subagent that checks each brief: every number must appear in the source text. Flag or remove anything it can't find. Wire it into src/verify.py."

**Why:** Hallucination checks are what finance employers worry about most. This is your strongest interview talking point.

## Step 6 — Email delivery (1 hr)
**Prompt:** "Build src/deliver.py to send one daily email containing all new briefs. Send no email if nothing is new."

**Check:** You get a clean, readable email.

## Step 7 — Run it on a schedule (1 hr)
**Prompt:** "Create .github/workflows/daily.yml to run main.py every weekday at 7am Eastern, commit new briefs and state, and read secrets from GitHub repo secrets."

**Then:** Add your secrets in GitHub → Settings → Secrets → Actions. Trigger one manual run.

## Step 8 — Bonus: log to Google Sheets (optional, 1–2 hrs) ⭐ course concept
Connect a Google Sheets MCP server and log ticker, date, form, bottom line and link for every brief. That gives you a searchable research log.

## Step 9 — Package it for your resume (2 hrs)
1. **README:** what it does, a diagram of the pipeline, how to run it, and which Claude Code features you used (CLAUDE.md, skill, subagent, scheduled runs).
2. **Demo video (60–90 sec):** a new filing comes in, the brief gets written and checked, and the email arrives. Use Loom or a screen recording.
3. **Measure it:** time how long you take to read a 10-Q by hand vs. reading the brief. Put that number in your resume bullet.
4. **LinkedIn:** post the video with 3–4 lines on what you built and what you learned.

## Interview prep: be ready to explain
- How it finds new filings (EDGAR submissions API + state file)
- Why there's a verifier step (to catch made-up numbers)
- What happens when one ticker fails
- What you'd add next (comparing quarter to quarter, earnings call transcripts, a web dashboard)
