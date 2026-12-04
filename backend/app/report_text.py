"""Pull a markdown report out of a writer answer and check its headings.

A live run failed because the writer's final answer was the FileWriterTool
confirmation ("Content successfully written to report.md"). That string has
none of the six section titles, so a plain substring check reported every
section missing. These helpers ignore that confirmation, unwrap a code fence
or a short preamble, and match headings in a way that still accepts numbering,
bold markers, and any heading level.
"""

from __future__ import annotations

import json
import re
from typing import Any

from app.prompts import REQUIRED_SECTIONS

_FENCE = re.compile(r"```(?:markdown|md)?[^\n]*\n(.*?)```", re.IGNORECASE | re.DOTALL)
_ATX = re.compile(r"^#{1,6}\s+(.+?)\s*$", re.MULTILINE)
_BOLD = re.compile(r"^\*\*(.+?)\*\*\s*$", re.MULTILINE)
_NUMBER = re.compile(r"^\d+[.)]\s*")
_LINK = re.compile(r"https?://", re.IGNORECASE)
_TOOL_ACK = re.compile(
    r"successfully written to\b|file (?:was )?written\b|content written to\b",
    re.IGNORECASE,
)

DRAFT_WARNING = (
    "> Draft warning. The writer did not confirm every required section after "
    "retries. This is the best draft from the run. Use the report check before "
    "you treat a figure as fact."
)


class DraftMemory:
    """Reports seen by the guardrail, including attempts it sent back."""

    def __init__(self) -> None:
        self.attempts: list[str] = []

    def add(self, text: str) -> None:
        cleaned = (text or "").strip()
        if cleaned:
            self.attempts.append(cleaned)

    def best(self) -> str:
        return choose_draft(self.attempts)


def _normalize_title(title: str) -> str:
    cleaned = title.replace("**", "").replace("__", "").replace("`", "")
    cleaned = _NUMBER.sub("", cleaned.strip())
    cleaned = cleaned.strip(" .:-—")
    return " ".join(cleaned.lower().split())


def heading_titles(text: str) -> list[str]:
    """Titles from ATX headings and from a bold line used as a heading."""
    titles = [_normalize_title(match.group(1)) for match in _ATX.finditer(text or "")]
    titles.extend(_normalize_title(match.group(1)) for match in _BOLD.finditer(text or ""))
    return [title for title in titles if title]


def _section_present(titles: list[str], section: str) -> bool:
    needle = section.lower()
    return any(title == needle or needle in title for title in titles)


def missing_sections(text: str) -> list[str]:
    titles = heading_titles(text or "")
    return [section for section in REQUIRED_SECTIONS if not _section_present(titles, section)]


def has_source_link(text: str) -> bool:
    return bool(_LINK.search(text or ""))


def looks_like_tool_ack(text: str) -> bool:
    """True when the string is a file-tool confirmation, not a report."""
    stripped = (text or "").strip()
    if not stripped:
        return False
    if not _TOOL_ACK.search(stripped):
        return False
    return not heading_titles(stripped)


def unwrap_markdown(text: str) -> str:
    """Drop a wrapping code fence and a short preamble before the first heading."""
    body = (text or "").replace("\r\n", "\n").strip()
    if not body:
        return ""
    blocks = [block.strip() for block in _FENCE.findall(body) if block.strip()]
    if blocks:
        fenced = max(blocks, key=lambda block: (len(REQUIRED_SECTIONS) - len(missing_sections(block)), len(block)))
        outside = len(body) - len(fenced)
        if missing_sections(fenced) == [] or body.lstrip().startswith("```") or outside < 500:
            if len(missing_sections(fenced)) <= len(missing_sections(body)):
                body = fenced
    match = _ATX.search(body)
    if match and match.start() > 0 and match.start() < 500:
        body = body[match.start():]
    return body.strip()


def _stringify_content(content: Any) -> list[str]:
    if isinstance(content, str):
        return [content] if content.strip() else []
    if isinstance(content, list):
        pieces: list[str] = []
        for part in content:
            if isinstance(part, str) and part.strip():
                pieces.append(part)
            elif isinstance(part, dict):
                for key in ("text", "content", "markdown"):
                    value = part.get(key)
                    if isinstance(value, str) and value.strip():
                        pieces.append(value)
        return pieces
    return []


def _tool_arguments(call: Any) -> list[str]:
    if not isinstance(call, dict):
        return []
    args = call.get("arguments") if "arguments" in call else call.get("args")
    if isinstance(args, str):
        try:
            parsed = json.loads(args)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, dict):
            args = parsed
        elif args.strip():
            return [args]
    found: list[str] = []
    if isinstance(args, dict):
        for key in ("content", "text", "markdown", "file_content"):
            value = args.get(key)
            if isinstance(value, str) and value.strip():
                found.append(value)
    function = call.get("function")
    if isinstance(function, dict):
        found.extend(_tool_arguments(function))
    return found


def _message_candidates(result: Any) -> list[str]:
    messages = getattr(result, "messages", None) or []
    found: list[str] = []
    for message in messages:
        if isinstance(message, dict):
            content = message.get("content")
            tool_calls = message.get("tool_calls") or []
        else:
            content = getattr(message, "content", None)
            tool_calls = getattr(message, "tool_calls", None) or []
        found.extend(_stringify_content(content))
        for call in tool_calls:
            found.extend(_tool_arguments(call))
    return found


def extract_report(result: Any) -> str:
    """Choose the markdown report inside a task result.

    `result` may be a string or a CrewAI task output. A file-tool confirmation
    is kept only when nothing else in the result looks like the report.
    """
    if isinstance(result, str):
        raw_values = [result]
        extra: list[str] = []
    else:
        raw = getattr(result, "raw", None)
        raw_values = [raw] if isinstance(raw, str) and raw.strip() else []
        extra = _message_candidates(result)
    candidates = [unwrap_markdown(value) for value in [*raw_values, *extra] if value and value.strip()]
    candidates = [value for value in candidates if value]
    if not candidates:
        return ""
    return choose_draft(candidates)


def choose_draft(candidates: list[str]) -> str:
    """Prefer the candidate with the most required headings, then real links."""
    cleaned = [unwrap_markdown(value) for value in candidates if value and value.strip()]
    cleaned = [value for value in cleaned if value]
    if not cleaned:
        return ""

    def score(text: str) -> tuple[int, int, int, int]:
        present = len(REQUIRED_SECTIONS) - len(missing_sections(text))
        toolish = 1 if looks_like_tool_ack(text) else 0
        return (present, -toolish, 1 if has_source_link(text) else 0, len(text))

    return max(cleaned, key=score)


def annotate_draft(text: str) -> tuple[str, list[str]]:
    """Return markdown to save, plus any section names still missing."""
    cleaned = unwrap_markdown(text)
    missing = missing_sections(cleaned)
    if not cleaned:
        return "", list(REQUIRED_SECTIONS)
    if not missing:
        return cleaned if cleaned.endswith("\n") else cleaned + "\n", []
    if cleaned.startswith("> Draft warning."):
        body = cleaned
    else:
        body = f"{DRAFT_WARNING}\n\n{cleaned}"
    return body if body.endswith("\n") else body + "\n", missing


def make_report_guardrail(memory: DraftMemory):
    """Guardrail that retries a bad draft and remembers every attempt."""

    def report_guardrail(result):
        text = extract_report(result)
        memory.add(text)
        missing = missing_sections(text)
        if missing or looks_like_tool_ack(text):
            listed = ", ".join(missing or list(REQUIRED_SECTIONS))
            expected = ", ".join(f"## {section}" for section in REQUIRED_SECTIONS)
            return False, (
                "The report is missing these sections: "
                + listed
                + ". Your final answer must be the markdown report itself, with these headings: "
                + expected
                + ". Do not wrap it in a code fence, and do not answer with a file-tool confirmation."
            )
        if not has_source_link(text):
            return False, (
                "Every price needs a markdown link to an http or https page. "
                "Return the full markdown report again, with those links kept."
            )
        return True, text if text.endswith("\n") else text + "\n"

    return report_guardrail


def guardrail_failure(exc: BaseException) -> bool:
    message = str(exc).lower()
    return "guardrail" in message and "validation" in message
