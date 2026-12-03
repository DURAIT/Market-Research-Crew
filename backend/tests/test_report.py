"""Dry-run reports, the section audit, and PDF export."""

from app.dry_run import build_report
from app.models import IdeaInput
from app.pdf_export import render_pdf
from app.prompts import REQUIRED_SECTIONS
from app.report_audit import run_audit


def _idea(**overrides) -> IdeaInput:
    payload = {
        "idea": "neighborhood sourdough subscription",
        "city": "Pune",
        "target_customer": "young families who bake on Sundays",
        "known_competitors": ["Oven Lane", "Crumb Club"],
        "process": "sequential",
        "dry_run": True,
        "dry_run_delay_ms": 0,
    }
    payload.update(overrides)
    return IdeaInput(**payload)


def test_generic_report_follows_the_brief_and_has_six_sections():
    report = build_report(_idea())
    audit = run_audit(report)
    assert audit["complete"] is True
    assert audit["sections_missing"] == []
    assert audit["competitor_rows"] >= 3
    assert audit["source_link_count"] >= 3
    assert "Pune" in report
    assert "sourdough" in report
    assert "Oven Lane" in report
    assert "Crumb Club" in report
    assert "young families" in report
    for section in REQUIRED_SECTIONS:
        assert section in report


def test_a_different_city_does_not_reuse_the_previous_report():
    pune = build_report(_idea())
    lisbon = build_report(
        _idea(
            idea="evening ceramic studio membership",
            city="Lisbon",
            target_customer="design students",
            known_competitors=[],
        )
    )
    assert "Pune" in pune and "Pune" not in lisbon
    assert "Lisbon" in lisbon and "Lisbon" not in pune
    assert "ceramic" in lisbon
    assert run_audit(lisbon)["competitor_rows"] >= 3


def test_millet_sample_uses_the_assignment_illustration():
    report = build_report(
        _idea(
            idea="Healthy millet meal boxes delivered for lunch",
            city="Coimbatore",
            target_customer="Office workers, age 25 to 40",
            known_competitors=[],
        )
    )
    assert "GreenBowl Coimbatore" in report
    assert "MilletBite Foods" in report
    assert "FitPlate Express" in report
    assert "Rs 180" in report
    assert "Rs 199" in report
    assert "Dry run" in report
    assert run_audit(report)["complete"] is True


def test_braces_in_the_idea_do_not_break_the_report():
    report = build_report(_idea(idea="save {cash} meal club"))
    assert "save {cash} meal club" in report
    assert run_audit(report)["complete"] is True


def test_audit_flags_a_short_report():
    audit = run_audit("# Notes\n\nNo table here.\n")
    assert audit["complete"] is False
    assert "Key Competitors" in audit["sections_missing"]
    assert audit["source_link_count"] == 0


def test_pdf_contains_a_real_document():
    report = build_report(_idea())
    pdf = render_pdf(report, _idea())
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 800
