"""The report guardrail reads the markdown, not a file-tool confirmation."""

from types import SimpleNamespace

from app.prompts import REQUIRED_SECTIONS
from app.report_audit import run_audit
from app.report_text import (
    DraftMemory,
    annotate_draft,
    choose_draft,
    guardrail_failure,
    make_report_guardrail,
    missing_sections,
)

VALID = """# Competitor Report: Millet, Coimbatore

## Key Competitors

| Competitor | Price | Offer | Channel | Source |
| --- | --- | --- | --- | --- |
| GreenBowl | [Rs 180](https://example.com/greenbowl) | 5 meals | Swiggy | [source](https://example.com/greenbowl) |
| MilletBite | [Rs 150](https://example.com/milletbite) | bowls | WhatsApp | [source](https://example.com/milletbite) |
| FitPlate | [Rs 240](https://example.com/fitplate) | bowls | Own app | [source](https://example.com/fitplate) |

## What Customers Complain About

Same menu every day. [source](https://example.com/greenbowl)

## Market Gap

No monthly office subscription under Rs 200. [source](https://example.com/fitplate)

## Recommended Positioning

Fresh millet lunch, near offices, every day, Rs 199 per meal.

## 30-Day Launch Plan

1. Week 1. Walk office parks in Coimbatore.
2. Week 2. Pilot 30 meals.
3. Week 3. Open a subscription page.
4. Week 4. Collect 30 reviews.

## Sources

- [GreenBowl](https://example.com/greenbowl)
"""

NUMBERED = VALID.replace("## Key Competitors", "## 1. Key Competitors").replace(
    "## What Customers Complain About", "## 2) What Customers Complain About"
).replace("## Market Gap", "### 3. Market Gap").replace(
    "## Recommended Positioning", "## **4. Recommended Positioning**"
).replace("## 30-Day Launch Plan", "## 5. 30-Day Launch Plan").replace(
    "## Sources", "**6. Sources**"
)

FENCED = "Here is the finished report:\n\n```markdown\n" + VALID + "```\n"

TOOL_ACK = "Content successfully written to report.md"


def test_valid_report_passes_and_is_returned_as_markdown():
    memory = DraftMemory()
    guardrail = make_report_guardrail(memory)
    ok, text = guardrail(VALID)
    assert ok is True
    assert text.strip().startswith("# Competitor Report")
    assert missing_sections(text) == []
    assert "```" not in text


def test_fenced_report_is_unwrapped():
    ok, text = make_report_guardrail(DraftMemory())(FENCED)
    assert ok is True
    assert not text.lstrip().startswith("```")
    assert "Here is the finished report" not in text
    assert missing_sections(text) == []
    assert run_audit(FENCED)["complete"] is True
    assert run_audit(FENCED)["sections_missing"] == []


def test_numbered_bold_and_deeper_headings_count():
    ok, text = make_report_guardrail(DraftMemory())(NUMBERED)
    assert ok is True
    assert missing_sections(text) == []
    for section in REQUIRED_SECTIONS:
        assert section not in missing_sections(text)


def test_tool_result_string_is_not_a_report():
    memory = DraftMemory()
    ok, message = make_report_guardrail(memory)(TOOL_ACK)
    assert ok is False
    for section in REQUIRED_SECTIONS:
        assert section in message
    assert memory.best() == TOOL_ACK or "written" in memory.best().lower()


def test_tool_result_with_the_report_in_the_tool_call_uses_the_markdown():
    result = SimpleNamespace(
        raw=TOOL_ACK,
        messages=[
            {
                "role": "assistant",
                "content": "I'll save the report.",
                "tool_calls": [
                    {
                        "function": {
                            "name": "FileWriterTool",
                            "arguments": {"filename": "report.md", "content": VALID},
                        }
                    }
                ],
            }
        ],
    )
    ok, text = make_report_guardrail(DraftMemory())(result)
    assert ok is True
    assert "successfully written" not in text.lower()
    assert "## Key Competitors" in text
    assert missing_sections(text) == []


def test_failed_attempts_keep_the_best_draft_for_a_warning():
    memory = DraftMemory()
    guardrail = make_report_guardrail(memory)
    guardrail(TOOL_ACK)
    guardrail("## Key Competitors\n\nOnly one heading, no link.")
    saved, missing = annotate_draft(memory.best())
    assert saved.startswith("> Draft warning.")
    assert "Only one heading" in saved
    assert "Key Competitors" not in missing
    assert "Sources" in missing
    assert guardrail_failure(
        RuntimeError(
            "Task failed guardrail validation after 3 retries. Last error: missing sections"
        )
    )
    complete, none_missing = annotate_draft(VALID)
    assert none_missing == []
    assert not complete.startswith("> Draft warning.")


def test_choose_draft_prefers_the_report_over_the_tool_ack():
    chosen = choose_draft([TOOL_ACK, FENCED, "notes"])
    assert "GreenBowl" in chosen
    assert "successfully written" not in chosen.lower()
