"""Build the four-agent crew and, when asked, a manager for hierarchical mode.

Tools match the spec for research and reviews (SerperDevTool and
ScrapeWebsiteTool). Strategy has no tools. The report writer also has no tools:
its final answer is the markdown, and this app writes report.md. Every task
has a description, an expected output, and a context list.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from app.config import settings
from app.models import CompetitorResearch, IdeaInput, ReviewFindings, StrategyBrief
from app.prompts import MANAGER, TASKS, WORKERS
from app.report_text import (
    DraftMemory,
    annotate_draft,
    choose_draft,
    guardrail_failure,
    make_report_guardrail,
)

Publish = Callable[[dict], None]
PYDANTIC_MODELS = {
    "CompetitorResearch": CompetitorResearch,
    "ReviewFindings": ReviewFindings,
    "StrategyBrief": StrategyBrief,
}


def crew_inputs(idea: IdeaInput) -> dict[str, str]:
    """Values CrewAI interpolates into goals and task descriptions.

    User text is passed through ``str.format`` by CrewAI. Doubling braces in
    the values keeps a literal brace in the idea from being read as a variable.
    """
    def esc(value: str) -> str:
        return value.replace("{", "{{").replace("}", "}}")

    known = ", ".join(idea.known_competitors) if idea.known_competitors else "None named — discover them"
    return {
        "idea": esc(idea.idea),
        "city": esc(idea.city),
        "target_customer": esc(idea.target_customer),
        "known_competitors": esc(known),
    }


def _clip(text: str, limit: int = 700) -> str:
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def describe_step(step: Any) -> tuple[str, str]:
    """Turn a CrewAI agent step into a short progress line and a detail."""
    if step is None:
        return "Working", ""
    tool = getattr(step, "tool", None) or getattr(step, "tool_name", None)
    tool_input = getattr(step, "tool_input", None)
    thought = getattr(step, "thought", None) or getattr(step, "log", None) or ""
    text = getattr(step, "text", None) or getattr(step, "output", None) or ""
    if tool:
        query = ""
        if isinstance(tool_input, dict):
            for key in ("search_query", "query", "q", "website_url", "url", "description"):
                if tool_input.get(key):
                    query = str(tool_input[key])
                    break
            if not query:
                query = _clip(str(tool_input), 180)
        elif tool_input:
            query = _clip(str(tool_input), 180)
        message = f"Using {tool}" + (f": {query}" if query else "")
        return _clip(message, 300), _clip(str(thought or text), 400)
    message = _clip(str(text or thought or step), 280)
    return message or "Working", ""


def _stage_from_output(output: Any) -> str:
    name = str(getattr(output, "name", "") or "")
    if name in {"research", "reviews", "strategy", "write"}:
        return name
    description = str(getattr(output, "description", "") or "").lower()
    for key, needle in (
        ("research", "you are the research step"),
        ("reviews", "you are the reviews step"),
        ("strategy", "you are the strategy step"),
        ("write", "you are the writing step"),
    ):
        if needle in description:
            return key
    return "write"


def _agent_role(output: Any, fallback: str) -> str:
    agent = getattr(output, "agent", None)
    if isinstance(agent, str) and agent.strip():
        return agent.strip()
    role = getattr(agent, "role", None)
    if isinstance(role, str) and role.strip():
        return role.strip()
    return fallback


def build_llm() -> Any:
    from crewai import LLM

    return LLM(
        model=settings.openai_model,
        temperature=0.2,
        api_key=settings.openai_api_key or None,
    )


def _tools_for(kind: str, run_dir: Path) -> list[Any]:
    del run_dir
    from crewai_tools import ScrapeWebsiteTool, SerperDevTool

    if kind == "SerperDevTool":
        return [SerperDevTool()]
    if kind == "ScrapeWebsiteTool":
        return [ScrapeWebsiteTool()]
    return []


def _tools(names: list[str], run_dir: Path) -> list[Any]:
    tools: list[Any] = []
    for name in names:
        tools.extend(_tools_for(name, run_dir))
    return tools


def build_crew(
    idea: IdeaInput,
    run_dir: Path,
    on_step: Callable[[str, str, Any], None] | None = None,
    on_task: Callable[[Any], None] | None = None,
    drafts: DraftMemory | None = None,
) -> Any:
    from crewai import Agent, Crew, Process, Task

    llm = build_llm()
    specs = {spec["key"]: spec for spec in WORKERS}
    agents: dict[str, Any] = {}
    for spec in WORKERS:
        def step_callback(step: Any, *, role: str = spec["role"], stage: str = spec["stage"]) -> None:
            if on_step:
                on_step(role, stage, step)

        agents[spec["key"]] = Agent(
            role=spec["role"],
            goal=spec["goal"],
            backstory=spec["backstory"],
            tools=_tools(spec["tools"], run_dir),
            llm=llm,
            allow_delegation=spec["allow_delegation"],
            max_iter=spec["max_iter"],
            verbose=True,
            step_callback=step_callback,
        )

    manager = None
    if idea.process == "hierarchical":
        spec = MANAGER

        def manager_step(step: Any) -> None:
            if on_step:
                on_step(spec["role"], "idea", step)

        manager = Agent(
            role=spec["role"],
            goal=spec["goal"],
            backstory=spec["backstory"],
            tools=[],
            llm=llm,
            allow_delegation=True,
            max_iter=spec["max_iter"],
            verbose=True,
            step_callback=manager_step,
        )

    built_tasks: dict[str, Any] = {}
    ordered: list[Any] = []
    report_path = run_dir / "report.md"
    memory = drafts or DraftMemory()
    report_guardrail = make_report_guardrail(memory)
    for spec in TASKS:
        context = [built_tasks[key] for key in spec["context"]]
        kwargs: dict[str, Any] = {
            "name": spec["key"],
            "description": spec["description"],
            "expected_output": spec["expected_output"],
            "context": context,
        }
        # Sequential mode pins each task to its specialist. Hierarchical mode
        # leaves the assignment to the manager, which is how that process works.
        if idea.process == "sequential":
            kwargs["agent"] = agents[spec["agent"]]
        model = PYDANTIC_MODELS.get(spec["pydantic"] or "")
        if model is not None:
            kwargs["output_pydantic"] = model
        else:
            kwargs["markdown"] = True
            kwargs["output_file"] = str(report_path)
            kwargs["guardrail"] = report_guardrail
        task = Task(**kwargs)
        built_tasks[spec["key"]] = task
        ordered.append(task)

    crew_kwargs: dict[str, Any] = {
        "agents": [agents[spec["key"]] for spec in WORKERS],
        "tasks": ordered,
        "process": Process.sequential if idea.process == "sequential" else Process.hierarchical,
        "verbose": True,
        "memory": False,
        "cache": False,
    }
    if on_task:
        crew_kwargs["task_callback"] = on_task
    if manager is not None:
        crew_kwargs["manager_agent"] = manager
    return Crew(**crew_kwargs)


def _read_markdown_files(run_dir: Path) -> list[str]:
    found: list[str] = []
    for path in sorted(run_dir.rglob("*.md")):
        try:
            found.append(path.read_text(encoding="utf-8"))
        except OSError:
            continue
    return found


def kickoff_live(idea: IdeaInput, run_dir: Path, publish: Publish) -> str:
    """Run the real crew. Returns the best markdown report it produced.

    A guardrail failure after retries does not discard the run. The best draft
    seen by the guardrail is saved, with a warning when sections are still missing.
    """
    holder = {"stage": "research"}

    def on_step(role: str, stage: str, step: Any) -> None:
        message, detail = describe_step(step)
        active = holder["stage"] if role == "Research Manager" else stage
        publish(
            {
                "type": "tool" if message.startswith("Using ") else "status",
                "stage": active,
                "agent": role,
                "message": message,
                "detail": detail,
            }
        )

    def on_task(output: Any) -> None:
        stage = _stage_from_output(output)
        role = _agent_role(output, next(spec["role"] for spec in WORKERS if spec["stage"] == stage))
        raw = getattr(output, "raw", "") or ""
        publish(
            {
                "type": "finding",
                "stage": stage,
                "agent": role,
                "message": _done_message(stage),
                "detail": _clip(raw, 900),
            }
        )
        holder["stage"] = {"research": "reviews", "reviews": "strategy", "strategy": "write", "write": "deliver"}.get(
            stage, "deliver"
        )

    publish(
        {
            "type": "status",
            "stage": "idea",
            "agent": "Crew",
            "message": f"Brief filed for {idea.idea} in {idea.city}.",
            "detail": f"Target customer: {idea.target_customer}. Process: {idea.process}.",
        }
    )
    if idea.process == "hierarchical":
        publish(
            {
                "type": "status",
                "stage": "idea",
                "agent": "Research Manager",
                "message": "Manager is assigning the four specialists.",
                "detail": "Research, then reviews, then strategy, then the report. Prices need sources.",
            }
        )
    publish(
        {
            "type": "status",
            "stage": "research",
            "agent": "Market Researcher",
            "message": f"Looking for 3 to 5 competitors in {idea.city}.",
            "detail": "Tools: SerperDevTool and ScrapeWebsiteTool.",
        }
    )

    drafts = DraftMemory()
    crew = build_crew(idea, run_dir, on_step=on_step, on_task=on_task, drafts=drafts)
    guardrail_note = ""
    try:
        result = crew.kickoff(inputs=crew_inputs(idea))
    except Exception as exc:
        if not (guardrail_failure(exc) and drafts.attempts):
            raise
        guardrail_note = str(exc)
        raw = ""
    else:
        raw = getattr(result, "raw", None) or (str(result) if result is not None else "")

    best = choose_draft([raw, drafts.best(), *_read_markdown_files(run_dir)])
    if not best:
        if guardrail_note:
            raise RuntimeError(guardrail_note)
        raise RuntimeError("The crew finished without a report.")

    report, missing = annotate_draft(best)
    report_path = run_dir / "report.md"
    report_path.write_text(report, encoding="utf-8")
    if missing:
        publish(
            {
                "type": "status",
                "stage": "deliver",
                "agent": "Report Writer",
                "message": "Saved the best draft. The report check still shows missing sections.",
                "detail": "Still missing: " + ", ".join(missing),
            }
        )
    else:
        publish(
            {
                "type": "status",
                "stage": "deliver",
                "agent": "Report Writer",
                "message": "Report is ready to read, or to download as Markdown or PDF.",
                "detail": "Every price in a live report should still be checked against its source page.",
            }
        )
    return report


def _done_message(stage: str) -> str:
    return {
        "research": "Competitor research is in. Prices and channels are cited back to a page.",
        "reviews": "Review notes are in. Complaints are tied to a source.",
        "strategy": "Comparison, market gap, price, and launch plan are drafted.",
        "write": "The six-section report has been written.",
    }.get(stage, "Step finished.")
