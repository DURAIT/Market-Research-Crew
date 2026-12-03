"""In-memory run store. Reports are also written under backend/data/runs."""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from app.config import settings
from app.models import IdeaInput


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class RunRecord:
    id: str
    idea: IdeaInput
    status: str
    directory: Path
    events: list[dict] = field(default_factory=list)
    report_md: str | None = None
    pdf_path: Path | None = None
    error: str | None = None
    audit: dict | None = None
    created_at: str = field(default_factory=_now)
    lock: threading.Lock = field(default_factory=threading.Lock)


class RunStore:
    def __init__(self) -> None:
        self._runs: dict[str, RunRecord] = {}
        self._order: list[str] = []
        self._lock = threading.Lock()

    def create(self, idea: IdeaInput) -> RunRecord:
        run_id = uuid.uuid4().hex[:12]
        directory = settings.data_dir / run_id
        directory.mkdir(parents=True, exist_ok=True)
        record = RunRecord(id=run_id, idea=idea, status="running", directory=directory)
        with self._lock:
            self._runs[run_id] = record
            self._order.append(run_id)
            overflow = self._order[:-30]
            self._order = self._order[-30:]
            for old_id in overflow:
                self._runs.pop(old_id, None)
        return record

    def get(self, run_id: str) -> RunRecord | None:
        with self._lock:
            return self._runs.get(run_id)

    def add_event(self, run: RunRecord, event: dict) -> dict:
        with run.lock:
            stored = {
                "id": len(run.events) + 1,
                "ts": _now(),
                **event,
            }
            run.events.append(stored)
            return stored

    def events(self, run: RunRecord) -> list[dict]:
        with run.lock:
            return list(run.events)


store = RunStore()
