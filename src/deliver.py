"""Send one daily email with all of the day's new briefs, through Gmail SMTP.

No new briefs means no email. Settings come from environment variables
(.env locally, GitHub secrets in Actions):
  SMTP_USER      the Gmail address that sends the email
  SMTP_PASSWORD  a Gmail app password (not your normal password)
  EMAIL_TO       who receives it; separate several addresses with commas
"""

import os
import smtplib
from datetime import date
from email.message import EmailMessage

import markdown
from dotenv import load_dotenv

load_dotenv()

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465  # Gmail's SSL port

# Simple styling so the briefs' tables are readable in Gmail.
STYLE = """
<style>
  body { font-family: Arial, sans-serif; font-size: 14px; color: #222; max-width: 720px; }
  h1 { font-size: 18px; margin-top: 28px; }
  h2 { font-size: 15px; margin-bottom: 4px; }
  table { border-collapse: collapse; }
  th, td { border: 1px solid #ccc; padding: 4px 8px; text-align: left; }
  hr { border: none; border-top: 2px solid #ddd; margin: 28px 0; }
</style>
"""


def build_email(briefs, sender, recipients, today=None):
    """Build one email from a list of (filing, brief_markdown) pairs."""
    today = today or date.today()
    count = len(briefs)
    tickers = sorted({filing["ticker"] for filing, _ in briefs})

    msg = EmailMessage()
    msg["Subject"] = (f"SEC filing briefs {today.isoformat()}: {count} new "
                      f"({', '.join(tickers)})")
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)

    texts = [brief for _, brief in briefs]
    # Plain-text version for email apps that don't show HTML.
    msg.set_content("\n\n----------\n\n".join(texts))
    # HTML version: the same markdown, turned into HTML with real tables.
    html_parts = [markdown.markdown(text, extensions=["tables"]) for text in texts]
    msg.add_alternative(f"<html><head>{STYLE}</head><body>"
                        + "<hr>".join(html_parts) + "</body></html>",
                        subtype="html")
    return msg


def send_email(msg):
    """Log in to Gmail and send the message."""
    user = os.environ.get("SMTP_USER")
    password = os.environ.get("SMTP_PASSWORD")
    if not user or not password:
        raise RuntimeError("SMTP_USER and SMTP_PASSWORD must be set in .env.")

    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=30) as server:
        server.login(user, password)
        server.send_message(msg)


def deliver(briefs, dry_run=False):
    """Email the briefs. Returns True if an email was sent.

    With dry_run=True, builds the email and prints its subject but sends nothing.
    """
    if not briefs:
        print("No new briefs, so no email.")
        return False

    sender = os.environ.get("SMTP_USER", "")
    recipients = [a.strip() for a in os.environ.get("EMAIL_TO", "").split(",")
                  if a.strip()]
    if not recipients and not dry_run:
        raise RuntimeError("EMAIL_TO must be set in .env.")

    msg = build_email(briefs, sender, recipients)
    if dry_run:
        print(f"Dry run: would send \"{msg['Subject']}\" (not sent).")
        return False

    send_email(msg)
    print(f"Sent \"{msg['Subject']}\" to {len(recipients)} recipient(s).")
    return True
