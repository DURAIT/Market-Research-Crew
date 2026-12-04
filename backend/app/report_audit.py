"""Check a finished report for the six required sections and source links.

The check is a LangChain runnable. MarkdownHeaderTextSplitter pulls the headings
apart, then a small parser counts table rows and markdown links. This runs on
dry-run reports and on live reports, so the UI can show a report check without
a second model call.
"""

from __future__ import annotations

import re

from langchain_core.runnables import RunnableLambda
from langchain_text_splitters import MarkdownHeaderTextSplitter

from app.models import ReportAudit
from app.prompts import REQUIRED_SECTIONS
from app.report_text import missing_sections, unwrap_markdown

_LINK = re.compile(r"\[[^\]]+\]\((https?://[^)\s]+)\)")
_SPLITTER = MarkdownHeaderTextSplitter(
    headers_to_split_on=[("#", "h1"), ("##", "h2"), ("###", "h3")],
    strip_headers=False,
)


def _competitor_rows(markdown: str) -> int:
    """Count data rows in the first markdown table."""
    rows = 0
    in_table = False
    for line in markdown.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            if in_table:
                break
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if not cells or all(set(cell) <= set("-: ") for cell in cells):
            in_table = True
            continue
        if not in_table and "competitor" in stripped.lower():
            in_table = True
            continue
        in_table = True
        if any(cell for cell in cells):
            rows += 1
    return rows


def _analyze(markdown: str) -> dict:
    text = unwrap_markdown(markdown or "")
    missing = missing_sections(text)
    present = [section for section in REQUIRED_SECTIONS if section not in missing]
    try:
        docs = _SPLITTER.split_text(text) if text.strip() else []
    except Exception:
        docs = []
    headings: list[str] = []
    for doc in docs:
        for key in ("h1", "h2", "h3"):
            value = (doc.metadata or {}).get(key)
            if value and value not in headings:
                headings.append(str(value))
    link_count = len(_LINK.findall(text))
    rows = _competitor_rows(text)
    audit = ReportAudit(
        sections_present=present,
        sections_missing=missing,
        headings_found=headings,
        source_link_count=link_count,
        competitor_rows=rows,
        complete=not missing and link_count >= 1 and rows >= 3,
    )
    return audit.model_dump()


audit_report = RunnableLambda(_analyze)


def run_audit(markdown: str) -> dict:
    return audit_report.invoke(markdown or "")
