"""FastAPI surface: brief in, server-sent progress out, markdown and PDF back."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse

from app.config import settings
from app.models import IdeaInput, RunCreated, RunStatus
from app.prompts import MANAGER, STAGE_LABELS, WORKERS
from app.runner import start_run
from app.store import RunRecord, store

app = FastAPI(
    title="Grove",
    version="1.0.0",
    summary="Four-agent founder research crew.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=settings.cors_origin_regex,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _downloads(run_id: str) -> dict[str, str]:
    return {
        "markdown": f"/api/runs/{run_id}/report.md",
        "pdf": f"/api/runs/{run_id}/report.pdf",
    }


def _status(run: RunRecord) -> RunStatus:
    ready = run.status == "done" and bool(run.report_md)
    return RunStatus(
        id=run.id,
        status=run.status,
        dry_run=run.idea.dry_run,
        process=run.idea.process,
        idea=run.idea.idea,
        city=run.idea.city,
        target_customer=run.idea.target_customer,
        known_competitors=run.idea.known_competitors,
        events=store.events(run),
        report_md=run.report_md,
        audit=run.audit,
        error=run.error,
        downloads=_downloads(run.id) if ready else None,
    )


def _get_run(run_id: str) -> RunRecord:
    run = store.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="That run is not on this server.")
    return run


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "live_ready": settings.live_ready,
        "openai_configured": bool(settings.openai_api_key),
        "serper_configured": bool(settings.serper_api_key),
        "model": settings.openai_model,
        "force_dry_run": settings.force_dry_run,
        "processes": ["sequential", "hierarchical"],
        "stages": [{"id": key, "label": label} for key, label in STAGE_LABELS.items()],
    }


@app.get("/api/crew")
def crew_roster() -> dict:
    def card(spec: dict) -> dict:
        return {
            "role": spec["role"],
            "goal": spec["goal"],
            "backstory": spec["backstory"],
            "tools": spec["tools"],
            "stage": spec["stage"],
        }

    return {
        "process_default": "sequential",
        "agents": [card(spec) for spec in WORKERS],
        "manager": card(MANAGER),
        "sections": [
            "Key Competitors",
            "What Customers Complain About",
            "Market Gap",
            "Recommended Positioning",
            "30-Day Launch Plan",
            "Sources",
        ],
    }


@app.post("/api/runs", response_model=RunCreated)
def create_run(idea: IdeaInput) -> RunCreated:
    try:
        run = start_run(idea)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return RunCreated(id=run.id, status=run.status, dry_run=run.idea.dry_run, process=run.idea.process)


@app.get("/api/runs/{run_id}", response_model=RunStatus)
def get_run(run_id: str) -> RunStatus:
    return _status(_get_run(run_id))


@app.get("/api/runs/{run_id}/events")
async def stream_events(run_id: str) -> StreamingResponse:
    run = _get_run(run_id)

    async def generate():
        index = 0
        idle = 0
        while True:
            events = store.events(run)
            while index < len(events):
                payload = events[index]
                index += 1
                idle = 0
                yield _sse("progress", payload)
            if run.status in {"done", "error"} and index >= len(store.events(run)):
                body = _status(run).model_dump()
                yield _sse("done" if run.status == "done" else "run-error", body)
                break
            idle += 1
            if idle % 40 == 0:
                yield ": ping\n\n"
            await asyncio.sleep(0.15)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/runs/{run_id}/report.md")
def download_markdown(run_id: str) -> Response:
    run = _get_run(run_id)
    if run.status != "done" or not run.report_md:
        raise HTTPException(status_code=409, detail="The report is not ready yet.")
    filename = _filename(run, "md")
    return Response(
        content=run.report_md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/runs/{run_id}/report.pdf")
def download_pdf(run_id: str) -> Response:
    run = _get_run(run_id)
    if run.status != "done" or not run.report_md:
        raise HTTPException(status_code=409, detail="The report is not ready yet.")
    if run.pdf_path and Path(run.pdf_path).exists():
        data = Path(run.pdf_path).read_bytes()
    else:
        from app.pdf_export import render_pdf

        data = render_pdf(run.report_md, run.idea)
    filename = _filename(run, "pdf")
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _filename(run: RunRecord, ext: str) -> str:
    slug = "".join(ch.lower() if ch.isalnum() else "-" for ch in run.idea.city).strip("-")
    slug = slug or "report"
    return f"grove-{slug}.{ext}"


def _sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
