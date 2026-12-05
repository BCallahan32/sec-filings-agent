"""Tests for src/verify.py. A fake Claude client is used, so these tests
make no API calls and cost nothing."""

from types import SimpleNamespace

from src import verify

SOURCE = "Revenue was $96.2 billion, up 106%. Net income 59,688. Shares 11,000."

BRIEF = """# NVDA — 10-Q filed 2026-08-26
**Bottom line:** Revenue was $96.2 billion, up 106%.

## Numbers
| Metric | This period | Prior period | Change |
|---|---|---|---|
| Net income | $59,688 | — | — |

## Source
https://www.sec.gov/Archives/edgar/data/1045810/x/nvda.htm"""


def fake_client(reply):
    """A stand-in for anthropic.Anthropic() that returns a fixed reply."""
    class FakeMessages:
        calls = 0

        def create(self, **kwargs):
            FakeMessages.calls += 1
            return SimpleNamespace(stop_reason="end_turn",
                                   content=[SimpleNamespace(type="text", text=reply)])

    messages = FakeMessages()
    return SimpleNamespace(beta=SimpleNamespace(messages=messages)), messages


def test_numbers_in_brief_skips_title_and_source_link():
    assert verify.numbers_in_brief(BRIEF) == ["106", "59,688", "96.2"]


def test_appears_in_matches_whole_numbers_only():
    assert verify.appears_in("96.2", SOURCE)
    assert not verify.appears_in("1,000", SOURCE)  # only inside "11,000"
    assert not verify.appears_in("96", SOURCE)     # only inside "96.2"


def test_clean_brief_passes_without_calling_claude():
    client, messages = fake_client("should not be used")

    result = verify.verify_brief(BRIEF, SOURCE, client=client)

    assert result.passed and result.flagged == []
    assert result.brief == BRIEF
    assert messages.calls == 0


def test_planted_number_is_flagged_and_fixed_by_verifier():
    planted = BRIEF.replace("up 106%", "up 106%, with 4,500 new customers")
    reply = ("<report>4,500 new customers: removed, not in the filing.</report>"
             f"<brief>{BRIEF}</brief>")
    client, messages = fake_client(reply)

    result = verify.verify_brief(planted, SOURCE, client=client)

    assert result.flagged == ["4,500"]
    assert result.passed
    assert "4,500" not in result.brief
    assert messages.calls == 1


def test_number_the_verifier_misses_gets_a_warning():
    planted = BRIEF.replace("$59,688", "$77,777")
    reply = f"<report>All numbers verified.</report><brief>{planted}</brief>"
    client, _ = fake_client(reply)  # a verifier that wrongly changes nothing

    result = verify.verify_brief(planted, SOURCE, client=client)

    assert not result.passed
    assert result.unresolved == ["77,777"]
    assert "Unverified" in result.brief.splitlines()[1]


def test_agent_prompt_loads_without_yaml_header():
    prompt = verify.load_agent_prompt()

    assert not prompt.startswith("---")
    assert "name: filing-verifier" not in prompt
    assert "<report>" in prompt
