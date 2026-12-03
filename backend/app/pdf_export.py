"""Render the markdown report to a PDF the founder can download.

The markdown file is the source of truth. This exporter covers the subset the
crew is asked to write: headings, paragraphs, bullets, blockquotes, links, and
one comparison table.
"""

from __future__ import annotations

import re
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from app.models import IdeaInput

FONT_DIR = Path(__file__).resolve().parent / "fonts"
REGULAR = FONT_DIR / "DejaVuSans.ttf"
BOLD = FONT_DIR / "DejaVuSans-Bold.ttf"

_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")


def _plain(text: str) -> str:
    """Turn inline markdown into text that still shows the URL."""

    def repl(match: re.Match[str]) -> str:
        label, url = match.group(1), match.group(2)
        if label.strip() == url.strip():
            return url
        return f"{label} ({url})"

    cleaned = _LINK.sub(repl, text)
    cleaned = cleaned.replace("**", "").replace("__", "").replace("`", "")
    cleaned = cleaned.replace("*", "")
    return cleaned.strip()


def _parse_table_row(line: str) -> list[str]:
    return [_plain(cell.strip()) for cell in line.strip().strip("|").split("|")]


def _is_separator(line: str) -> bool:
    cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
    return bool(cells) and all(set(cell) <= set("-: ") and cell for cell in cells)


class _ReportPDF(FPDF):
    def __init__(self) -> None:
        super().__init__(format="A4", unit="mm")
        self.add_font("DejaVu", "", str(REGULAR))
        self.add_font("DejaVu", "B", str(BOLD))
        self.set_auto_page_break(auto=True, margin=18)
        self.set_margins(14, 16, 14)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("DejaVu", "", 8)
        self.set_text_color(90, 110, 96)
        self.cell(0, 8, f"Grove  ·  founder research report  ·  {self.page_no()}", align="L")


def _write_table(pdf: _ReportPDF, rows: list[list[str]]) -> None:
    if not rows:
        return
    width = pdf.epw
    col_count = max(len(row) for row in rows)
    # Bias a little width toward the offer and source columns when we have 7.
    if col_count >= 7:
        weights = [1.3, 1.1, 1.5, 1.1, 1.2, 1.2, 1.6]
    else:
        weights = [1.0] * col_count
    weights = weights[:col_count]
    while len(weights) < col_count:
        weights.append(1.0)
    total = sum(weights) or 1
    widths = [width * weight / total for weight in weights]

    pdf.set_draw_color(210, 214, 204)
    for index, row in enumerate(rows):
        padded = row + [""] * (col_count - len(row))
        line_height = 4.2
        # Estimate wrapped height so the row stays together.
        heights = []
        for cell, col_width in zip(padded, widths):
            text = cell or " "
            lines = pdf.multi_cell(
                col_width,
                line_height,
                text,
                dry_run=True,
                output="LINES",
                border=0,
            )
            heights.append(max(1, len(lines)) * line_height + 1.6)
        row_height = max(heights) if heights else line_height
        if pdf.get_y() + row_height > pdf.page_break_trigger:
            pdf.add_page()
        x0, y0 = pdf.get_x(), pdf.get_y()
        if index == 0:
            pdf.set_fill_color(20, 48, 38)
            pdf.set_text_color(255, 252, 246)
            pdf.set_font("DejaVu", "B", 7.5)
        else:
            pdf.set_fill_color(244, 247, 240) if index % 2 == 0 else pdf.set_fill_color(255, 252, 246)
            pdf.set_text_color(26, 36, 32)
            pdf.set_font("DejaVu", "", 7.5)
        x = x0
        for cell, col_width in zip(padded, widths):
            pdf.set_xy(x, y0)
            pdf.rect(x, y0, col_width, row_height, style="FD")
            pdf.set_xy(x + 1, y0 + 0.8)
            pdf.multi_cell(col_width - 2, line_height, cell or " ")
            x += col_width
        pdf.set_xy(x0, y0 + row_height)
    pdf.ln(2)
    pdf.set_text_color(26, 36, 32)


def render_pdf(markdown: str, idea: IdeaInput | None = None) -> bytes:
    """Return PDF bytes for a markdown report."""
    del idea  # The title already lives in the markdown.
    if not REGULAR.exists() or not BOLD.exists():
        raise FileNotFoundError(f"DejaVu fonts are missing in {FONT_DIR}")

    pdf = _ReportPDF()
    pdf.add_page()
    pdf.set_text_color(26, 36, 32)

    paragraph: list[str] = []
    table: list[list[str]] = []

    def flush_paragraph() -> None:
        if not paragraph:
            return
        text = _plain(" ".join(paragraph))
        paragraph.clear()
        if not text:
            return
        pdf.set_font("DejaVu", "", 10.5)
        pdf.set_text_color(26, 36, 32)
        pdf.multi_cell(0, 5.4, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(1.5)

    def flush_table() -> None:
        if not table:
            return
        rows = list(table)
        table.clear()
        _write_table(pdf, rows)

    for raw_line in (markdown or "").splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()
        if stripped.startswith("|"):
            flush_paragraph()
            if _is_separator(stripped):
                continue
            table.append(_parse_table_row(stripped))
            continue
        flush_table()
        if not stripped:
            flush_paragraph()
            continue
        if stripped.startswith("#"):
            flush_paragraph()
            level = len(stripped) - len(stripped.lstrip("#"))
            text = _plain(stripped[level:].strip())
            size = {1: 18, 2: 14, 3: 12}.get(level, 11)
            pdf.ln(1 if level > 1 else 0)
            pdf.set_font("DejaVu", "B", size)
            pdf.set_text_color(20, 48, 38)
            pdf.multi_cell(0, size * 0.45, text, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(1.2)
            pdf.set_text_color(26, 36, 32)
            continue
        if stripped.startswith(">"):
            flush_paragraph()
            text = _plain(stripped.lstrip(">").strip())
            pdf.set_fill_color(232, 240, 230)
            pdf.set_font("DejaVu", "", 10)
            pdf.set_text_color(36, 68, 50)
            pdf.multi_cell(0, 5.2, text, fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(1.5)
            pdf.set_text_color(26, 36, 32)
            continue
        if stripped[:2] in {"- ", "* "} or (stripped[:3].rstrip(".").isdigit() and stripped[1:3] in {". ", ") "}):
            flush_paragraph()
            text = _plain(re.sub(r"^(\d+[.)]|[-*])\s+", "", stripped))
            pdf.set_font("DejaVu", "", 10.5)
            pdf.set_text_color(26, 36, 32)
            pdf.multi_cell(0, 5.2, f"•  {text}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            continue
        paragraph.append(stripped)

    flush_table()
    flush_paragraph()
    return bytes(pdf.output())
