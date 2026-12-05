"""Tests for src/deliver.py. A fake SMTP server is used, so no email is sent."""

from datetime import date

import pytest

from src import deliver

FILING = {"ticker": "AAPL", "form": "8-K", "filing_date": "2026-11-09"}
BRIEF = """# AAPL — 8-K filed 2026-11-09
**Bottom line:** Apple sold notes.

## Numbers
| Metric | This period | Prior period | Change |
|---|---|---|---|
| Notes due 2028 | $500,000,000 | — | — |"""


class FakeSMTP:
    """Records what would have been sent instead of talking to Gmail."""
    sent = []

    def __init__(self, host, port, timeout):
        self.host = host

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def login(self, user, password):
        self.user = user

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)


@pytest.fixture
def fake_gmail(monkeypatch):
    FakeSMTP.sent = []
    monkeypatch.setattr(deliver.smtplib, "SMTP_SSL", FakeSMTP)
    monkeypatch.setenv("SMTP_USER", "sender@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "app-password")
    monkeypatch.setenv("EMAIL_TO", "a@example.com, b@example.com")
    return FakeSMTP.sent


def test_build_email_has_subject_text_and_html_table():
    msg = deliver.build_email([(FILING, BRIEF)], "s@example.com", ["a@example.com"],
                              today=date(2026, 12, 4))

    assert msg["Subject"] == "SEC filing briefs 2026-12-04: 1 new (AAPL)"
    plain = msg.get_body(("plain",)).get_content()
    html = msg.get_body(("html",)).get_content()
    assert "Apple sold notes" in plain
    assert "<table>" in html and "<td>$500,000,000</td>" in html


def test_deliver_sends_one_email_to_every_recipient(fake_gmail):
    assert deliver.deliver([(FILING, BRIEF), (FILING, BRIEF)]) is True

    assert len(fake_gmail) == 1
    assert fake_gmail[0]["To"] == "a@example.com, b@example.com"


def test_no_briefs_means_no_email(fake_gmail):
    assert deliver.deliver([]) is False
    assert fake_gmail == []


def test_dry_run_sends_nothing(fake_gmail):
    assert deliver.deliver([(FILING, BRIEF)], dry_run=True) is False
    assert fake_gmail == []


def test_missing_password_is_a_clear_error(fake_gmail, monkeypatch):
    monkeypatch.delenv("SMTP_PASSWORD")
    with pytest.raises(RuntimeError, match="SMTP_PASSWORD"):
        deliver.deliver([(FILING, BRIEF)])
