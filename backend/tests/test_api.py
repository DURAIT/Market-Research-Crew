"""HTTP contract: health, dry-run progress, and downloads."""

from __future__ import annotations

import time

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app


def _payload(**overrides):
    body = {
        "idea": "neighborhood sourdough subscription",
        "city": "Pune",
        "target_customer": "young families who bake on Sundays",
        "known_competitors": ["Oven Lane"],
        "process": "sequential",
        "dry_run": True,
        "dry_run_delay_ms": 0,
    }
    body.update(overrides)
    return body


def test_health_and_roster(data_dir):
    del data_dir
    client = TestClient(app)
    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["processes"] == ["sequential", "hierarchical"]
    roster = client.get("/api/crew").json()
    roles = [agent["role"] for agent in roster["agents"]]
    assert roles == [
        "Market Researcher",
        "Review Analyst",
        "Strategy Analyst",
        "Report Writer",
    ]
    assert roster["agents"][2]["tools"] == []
    assert "SerperDevTool" in roster["agents"][0]["tools"]
    assert roster["manager"]["role"] == "Research Manager"


def test_live_run_without_keys_is_rejected(data_dir, monkeypatch):
    del data_dir
    monkeypatch.setattr(settings, "openai_api_key", "")
    monkeypatch.setattr(settings, "serper_api_key", "")
    client = TestClient(app)
    response = client.post("/api/runs", json=_payload(dry_run=False))
    assert response.status_code == 400
    assert "dry run" in response.json()["detail"].lower()


def test_dry_run_streams_and_downloads(data_dir):
    del data_dir
    client = TestClient(app)
    created = client.post("/api/runs", json=_payload(process="hierarchical")).json()
    assert created["dry_run"] is True
    assert created["process"] == "hierarchical"

    status = None
    for _ in range(50):
        status = client.get(f"/api/runs/{created['id']}").json()
        if status["status"] in {"done", "error"}:
            break
        time.sleep(0.05)
    assert status is not None
    assert status["status"] == "done", status.get("error")
    assert "Pune" in status["report_md"]
    assert "Oven Lane" in status["report_md"]
    assert status["audit"]["complete"] is True
    agents = {event["agent"] for event in status["events"]}
    assert "Market Researcher" in agents
    assert "Review Analyst" in agents
    assert "Strategy Analyst" in agents
    assert "Report Writer" in agents
    assert "Research Manager" in agents
    stages = {event["stage"] for event in status["events"]}
    assert {"idea", "research", "reviews", "strategy", "write", "deliver"} <= stages

    with client.stream("GET", f"/api/runs/{created['id']}/events") as response:
        assert response.status_code == 200
        text = "".join(response.iter_text())
    assert "event: progress" in text
    assert "event: done" in text

    markdown = client.get(f"/api/runs/{created['id']}/report.md")
    assert markdown.status_code == 200
    assert "Key Competitors" in markdown.text
    assert "attachment" in markdown.headers["content-disposition"]

    pdf = client.get(f"/api/runs/{created['id']}/report.pdf")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")


def test_unknown_run_is_a_404(data_dir):
    del data_dir
    client = TestClient(app)
    assert client.get("/api/runs/missing").status_code == 404
