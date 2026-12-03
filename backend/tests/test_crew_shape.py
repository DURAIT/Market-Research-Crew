"""The live crew matches the spec: four specialists, task context, optional manager.

These tests build the crew objects. They do not call the model or Serper.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from app.models import IdeaInput
from app.prompts import REQUIRED_SECTIONS, WORKERS


def _idea(process: str) -> IdeaInput:
    return IdeaInput(
        idea="healthy millet meal boxes",
        city="Coimbatore",
        target_customer="office workers",
        known_competitors=["GreenBowl"],
        process=process,
        dry_run=False,
    )


@pytest.fixture()
def crew_env(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-dummy-key-0001")
    monkeypatch.setenv("SERPER_API_KEY", "serper-test-dummy")
    from app.config import settings

    monkeypatch.setattr(settings, "openai_api_key", "sk-test-dummy-key-0001")
    monkeypatch.setattr(settings, "serper_api_key", "serper-test-dummy")
    monkeypatch.setattr(settings, "openai_model", "openai/gpt-4o-mini")
    os.environ["OPENAI_API_KEY"] = "sk-test-dummy-key-0001"
    os.environ["SERPER_API_KEY"] = "serper-test-dummy"
    return tmp_path


def _tool_names(agent) -> list[str]:
    names = []
    for tool in agent.tools or []:
        names.append(tool.__class__.__name__)
    return names


def test_sequential_crew_has_four_specialists_and_a_context_chain(crew_env: Path):
    from app.crew_builder import build_crew, crew_inputs

    crew = build_crew(_idea("sequential"), crew_env)
    roles = [agent.role for agent in crew.agents]
    assert roles == [spec["role"] for spec in WORKERS]
    goals = [agent.goal for agent in crew.agents]
    stories = [agent.backstory for agent in crew.agents]
    assert len(set(goals)) == 4
    assert len(set(stories)) == 4
    assert all(goals) and all(stories)

    by_role = {agent.role: agent for agent in crew.agents}
    assert _tool_names(by_role["Market Researcher"]) == ["SerperDevTool", "ScrapeWebsiteTool"]
    assert _tool_names(by_role["Review Analyst"]) == ["SerperDevTool", "ScrapeWebsiteTool"]
    assert _tool_names(by_role["Strategy Analyst"]) == []
    assert _tool_names(by_role["Report Writer"]) == ["FileWriterTool"]
    assert by_role["Strategy Analyst"].allow_delegation is False

    assert [task.name for task in crew.tasks] == ["research", "reviews", "strategy", "write"]
    research, reviews, strategy, write = crew.tasks
    for task in crew.tasks:
        assert task.description.strip()
        assert task.expected_output.strip()
    assert list(research.context or []) == []
    assert [item.name for item in reviews.context] == ["research"]
    assert [item.name for item in strategy.context] == ["research", "reviews"]
    assert [item.name for item in write.context] == ["research", "reviews", "strategy"]
    assert research.agent.role == "Market Researcher"
    assert reviews.agent.role == "Review Analyst"
    assert strategy.agent.role == "Strategy Analyst"
    assert write.agent.role == "Report Writer"
    assert research.output_pydantic is not None
    assert strategy.output_pydantic is not None
    assert write.output_file.endswith("report.md")

    inputs = crew_inputs(_idea("sequential"))
    assert "Coimbatore" in inputs["city"]
    assert "GreenBowl" in inputs["known_competitors"]
    # The guardrail looks for the six section names the writer was given.
    for section in REQUIRED_SECTIONS:
        assert section in write.description


def test_hierarchical_crew_uses_a_manager(crew_env: Path):
    from crewai import Process

    from app.crew_builder import build_crew

    crew = build_crew(_idea("hierarchical"), crew_env)
    assert crew.process == Process.hierarchical
    manager = crew.manager_agent
    assert manager is not None
    assert manager.role == "Research Manager"
    assert manager.allow_delegation is True
    assert manager.tools == [] or list(manager.tools or []) == []
    worker_roles = [agent.role for agent in crew.agents]
    assert "Research Manager" not in worker_roles
    assert len(worker_roles) == 4
    for task in crew.tasks:
        assert task.description.strip()
        assert task.expected_output.strip()
        assert task.context is not None
    # The manager assigns work, so tasks are not pre-pinned to a worker.
    assert all(task.agent is None for task in crew.tasks)
