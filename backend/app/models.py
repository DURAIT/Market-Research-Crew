"""Pydantic models for the brief, the crew's structured task outputs, and the API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class IdeaInput(BaseModel):
    """What the founder types into the form."""

    idea: str = Field(min_length=3, max_length=400)
    city: str = Field(min_length=2, max_length=120)
    target_customer: str = Field(min_length=3, max_length=400)
    known_competitors: list[str] = Field(default_factory=list, max_length=8)
    process: Literal["sequential", "hierarchical"] = "sequential"
    dry_run: bool = False
    dry_run_delay_ms: int = Field(default=450, ge=0, le=5000)

    @field_validator("idea", "city", "target_customer")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("This field needs a value")
        return cleaned

    @field_validator("known_competitors")
    @classmethod
    def clean_competitors(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in value:
            name = " ".join(str(item).split()).strip(" ,;")
            key = name.lower()
            if not name or key in {"none", "n/a", "na", "-", "null"} or key in seen:
                continue
            seen.add(key)
            cleaned.append(name[:120])
        return cleaned[:8]


class Competitor(BaseModel):
    name: str
    price: str = Field(description="Price as published, with currency. Use 'not published' when the page has no price.")
    offer: str
    channel: str
    strength: str = ""
    weakness: str = ""
    source_url: str = Field(description="Page the price and the other claims in this row came from.")


class CompetitorResearch(BaseModel):
    competitors: list[Competitor]
    notes: str = ""


class ReviewItem(BaseModel):
    competitor: str
    likes: list[str]
    complaints: list[str]
    source_urls: list[str]


class ReviewFindings(BaseModel):
    reviews: list[ReviewItem]
    patterns: str = ""


class StrategyBrief(BaseModel):
    market_gap: str
    recommended_positioning: str = Field(description="One sentence a founder can say, including a price.")
    recommended_price: str
    launch_plan: list[str] = Field(description="Four week-sized steps.")
    rationale: str = ""


class ReportAudit(BaseModel):
    sections_present: list[str]
    sections_missing: list[str]
    headings_found: list[str]
    source_link_count: int
    competitor_rows: int
    complete: bool


class RunCreated(BaseModel):
    id: str
    status: str
    dry_run: bool
    process: Literal["sequential", "hierarchical"]


class RunStatus(BaseModel):
    id: str
    status: str
    dry_run: bool
    process: str
    idea: str
    city: str
    target_customer: str
    known_competitors: list[str]
    events: list[dict]
    report_md: str | None = None
    audit: dict | None = None
    error: str | None = None
    downloads: dict[str, str] | None = None
