"""Start a crew run on a background thread and record its progress."""

from __future__ import annotations

import threading

from app.config import settings
from app.dry_run import simulate
from app.models import IdeaInput
from app.pdf_export import render_pdf
from app.report_audit import run_audit
from app.store import RunRecord, store


def start_run(idea: IdeaInput) -> RunRecord:
    if not idea.dry_run and not settings.live_ready:
        raise RuntimeError("Live research needs OPENAI_API_KEY and SERPER_API_KEY, or turn on dry run.")
    if settings.force_dry_run:
        idea = idea.model_copy(update={"dry_run": True})
    run = store.create(idea)
    thread = threading.Thread(target=_execute, args=(run,), name=f"grove-{run.id}", daemon=True)
    thread.start()
    return run


def _execute(run: RunRecord) -> None:
    try:
        if run.idea.dry_run:
            report = simulate(
                run.idea,
                publish=lambda event: store.add_event(run, event),
                delay_s=run.idea.dry_run_delay_ms / 1000,
            )
        else:
            from app.crew_builder import kickoff_live

            report = kickoff_live(run.idea, run.directory, lambda event: store.add_event(run, event))
        report_path = run.directory / "report.md"
        report_path.write_text(report, encoding="utf-8")
        pdf_path = run.directory / "report.pdf"
        pdf_path.write_bytes(render_pdf(report, run.idea))
        run.report_md = report
        run.pdf_path = pdf_path
        run.audit = run_audit(report)
        run.status = "done"
        store.add_event(
            run,
            {
                "type": "report",
                "stage": "deliver",
                "agent": "Report Writer",
                "message": "Saved report.md.",
                "detail": f"Sections missing: {', '.join(run.audit['sections_missing']) or 'none'}.",
            },
        )
    except Exception as exc:  # noqa: BLE001 — surface the failure on the run, keep the server up
        run.status = "error"
        run.error = str(exc) or exc.__class__.__name__
        store.add_event(
            run,
            {
                "type": "error",
                "stage": "deliver",
                "agent": "Crew",
                "message": "The crew stopped before the report was ready.",
                "detail": run.error,
            },
        )
