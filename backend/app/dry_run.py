"""Illustrative crew run used when API keys are absent, or when the founder asks.

The report follows the same six sections as a live run and is filled in from the
brief, so a different idea and city change the text without a code change.
Figures are labeled illustrative. They are not live search results.
"""

from __future__ import annotations

import re
import time
from typing import Callable

from app.models import IdeaInput

Publish = Callable[[dict], None]


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "competitor"


def _cell(text: str) -> str:
    return " ".join(text.replace("|", "/").replace("\n", " ").split())


def _link(label: str, url: str) -> str:
    return f"[{_cell(label)}]({url})"


def _is_millet_sample(idea: IdeaInput) -> bool:
    return "millet" in idea.idea.lower() and "coimbatore" in idea.city.lower()


def _source(name: str) -> str:
    return f"https://example.com/dry-run/{_slug(name)}"


def _names(idea: IdeaInput) -> list[str]:
    names = list(idea.known_competitors)
    city = idea.city
    niche = _niche(idea.idea)
    fillers = [
        f"{city} Table",
        f"Northside {niche}",
        f"Daily {niche}",
        f"{city} Market Co.",
    ]
    for filler in fillers:
        if len(names) >= 4:
            break
        if filler.lower() not in {name.lower() for name in names}:
            names.append(filler)
    return names[:5]


def _niche(idea_text: str) -> str:
    words = [word for word in re.sub(r"[^A-Za-z0-9 ]", " ", idea_text).split() if len(word) > 2]
    stop = {"the", "and", "for", "with", "from", "your", "our", "per", "near", "into"}
    kept = [word.capitalize() for word in words if word.lower() not in stop]
    if not kept:
        return "Offer"
    return " ".join(kept[:2])


def _generic_rows(idea: IdeaInput) -> list[dict]:
    channels = ["Own website", "WhatsApp orders", "Local delivery app", "Weekend market stall", "Own app"]
    prices = ["Illustrative 99", "Illustrative 149", "Illustrative 189", "Illustrative 240", "Illustrative 280"]
    offers = [
        f"A basic version of {idea.idea}, sold one order at a time",
        f"{idea.idea} aimed at regulars, with a short fixed menu",
        f"A premium take on {idea.idea}, with add-ons",
        f"A weekend-only version of {idea.idea}",
        f"{idea.idea} bundled as a monthly pack",
    ]
    strengths = [
        "Easy to find and already taking orders",
        "Lowest illustrative price in this set",
        "Clear offer for a picky customer",
        "Shows up where people already shop",
        "Subscription language is already on the page",
    ]
    weaknesses = [
        "No weekly slot. The customer reorders from scratch.",
        "The menu barely changes, so regulars get bored.",
        f"The delivery window misses when {idea.target_customer} can receive it.",
        "Hard to subscribe. Payment is one order at a time.",
        "The illustrative price sits above what a weekly habit can carry.",
    ]
    likes = [
        "Customers praise the convenience of ordering again.",
        "Customers praise the price when it is the cheap option.",
        "Customers praise quality when the offer is specific.",
        "Customers praise being able to pick it up nearby.",
    ]
    complaints = [
        "Same menu every time, gets boring within a couple of weeks.",
        "No monthly or weekly subscription, so busy people drop off.",
        f"Unreliable timing for {idea.target_customer}.",
        "Portions or packs feel mismatched to a repeat order.",
    ]
    rows = []
    for index, name in enumerate(_names(idea)):
        url = _source(name)
        rows.append(
            {
                "name": name,
                "price": prices[index % len(prices)],
                "offer": offers[index % len(offers)],
                "channel": channels[index % len(channels)],
                "strength": strengths[index % len(strengths)],
                "weakness": weaknesses[index % len(weaknesses)],
                "url": url,
                "like": likes[index % len(likes)],
                "complaint": complaints[index % len(complaints)],
            }
        )
    return rows


def _millet_rows() -> list[dict]:
    """Illustrative numbers from the assignment sample. Not a live search."""
    return [
        {
            "name": "GreenBowl Coimbatore",
            "price": "Rs 180",
            "offer": "5 millet meals a week",
            "channel": "Swiggy, own app",
            "strength": "Strong brand",
            "weakness": "Same menu daily",
            "url": _source("GreenBowl Coimbatore"),
            "like": "Customers praise the brand and the fact that lunch just shows up.",
            "complaint": "Same menu every day, gets boring in a week.",
        },
        {
            "name": "MilletBite Foods",
            "price": "Rs 150",
            "offer": "Breakfast bowls",
            "channel": "WhatsApp order",
            "strength": "Low price",
            "weakness": "Unreliable delivery",
            "url": _source("MilletBite Foods"),
            "like": "Customers praise the price when they only want one bowl.",
            "complaint": "Delivery timing is unreliable, and the menu repeats.",
        },
        {
            "name": "FitPlate Express",
            "price": "Rs 240",
            "offer": "High protein millet bowls",
            "channel": "Own app",
            "strength": "Calorie tracking",
            "weakness": "Expensive",
            "url": _source("FitPlate Express"),
            "like": "Customers praise the calorie tracking.",
            "complaint": "No monthly subscription option, and the price feels high for a daily lunch.",
        },
    ]


def _render(idea: IdeaInput, rows: list[dict], *, millet: bool) -> str:
    customer = _cell(idea.target_customer)
    city = _cell(idea.city)
    business = _cell(idea.idea)
    header = [
        f"# Competitor Report: {business}, {city}",
        "",
        (
            "> Dry run. This report is an illustrative example shaped to your idea, "
            "city, and customer. Prices, complaints, and links are sample figures so "
            "you can see the format. Add OPENAI_API_KEY and SERPER_API_KEY and turn "
            "off dry run for live sourced research."
        ),
        "",
        f"Prepared for: {customer}.",
        "",
    ]
    if millet:
        header.append(
            "The competitor set below is the assignment's illustrative millet example "
            "(GreenBowl, MilletBite, FitPlate). It is not a live crawl of Coimbatore."
        )
        header.append("")
    if idea.known_competitors and millet:
        named = ", ".join(_cell(name) for name in idea.known_competitors)
        header.append(
            f"You also named: {named}. A live run would check those names against the market."
        )
        header.append("")

    table = [
        "## 1. Key Competitors",
        "",
        "| Competitor | Price | Offer | Channel | Strength | Weakness | Source |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        table.append(
            "| "
            + " | ".join(
                [
                    _cell(row["name"]),
                    _link(row["price"], row["url"]),
                    _cell(row["offer"]),
                    _cell(row["channel"]),
                    _cell(row["strength"]),
                    _cell(row["weakness"]),
                    _link("Source page", row["url"]),
                ]
            )
            + " |"
        )
    table.append("")

    complaints = ["## 2. What Customers Complain About", ""]
    for row in rows:
        complaints.append(f"**{_cell(row['name'])}.** {_cell(row['complaint'])} {_link('Source', row['url'])}")
        complaints.append("")
        complaints.append(f"What they like: {_cell(row['like'])}")
        complaints.append("")
    if millet:
        complaints.append(
            "Pattern across all three: the menu gets boring, and nobody offers a rotating "
            "weekly menu with a monthly office subscription. "
            + _link("Illustrative review slot", _source("millet complaints"))
        )
    else:
        complaints.append(
            f"Pattern across this set: {customer} in {city} can place a one-off order, "
            "but the illustrative complaints cluster around a menu that does not change "
            "and no weekly subscription. A live run has to confirm that pattern on real review pages. "
            + _link("Illustrative review slot", _source(business + " reviews"))
        )
    complaints.append("")

    if millet:
        gap = (
            "## 3. Market Gap\n\n"
            "No one in this illustrative set offers a rotating weekly menu with a monthly "
            "office subscription under Rs 200 per meal. GreenBowl repeats the menu, "
            "MilletBite is a breakfast bowl with uneven delivery, and FitPlate is priced "
            "at Rs 240. "
            + _link("GreenBowl sample page", rows[0]["url"])
        )
        positioning = (
            "## 4. Recommended Positioning\n\n"
            "**Fresh millet lunch, near offices, every day, Rs 199 per meal.**\n\n"
            "This is the crew's judgment for the sample, not a sourced price. It sits "
            f"under FitPlate's illustrative Rs 240 and just above GreenBowl's Rs 180, "
            f"and it speaks to {customer} who want lunch handled for them.\n"
        )
        plan = f"""## 5. 30-Day Launch Plan

1. **Week 1.** Walk office parks in {city} and tie up with 12 pickup points that {customer} already pass.
2. **Week 2.** Run a 30-meal pilot of a rotating millet menu at the illustrative Rs 199 price. Write down what people refuse.
3. **Week 3.** Open a monthly subscription page and publish next week's menu before the week starts.
4. **Week 4.** Collect 30 reviews and drop any dish that shows up in the "same menu" complaint.
"""
    else:
        mid = rows[min(1, len(rows) - 1)]
        gap = (
            "## 3. Market Gap\n\n"
            f"In {city}, {customer} can buy pieces of this idea ({business}), but the "
            "illustrative set shows a hole a live crew should test: no offer combines a "
            "rotating menu, a reliable weekly slot, and a price between the cheapest and "
            f"the premium option. The cheapest illustrative row is {rows[0]['name']} at "
            f"{rows[0]['price']}. "
            + _link("Sample page", rows[0]["url"])
        )
        positioning = (
            "## 4. Recommended Positioning\n\n"
            f"**{business} for {customer} in {city}, on a weekly slot, at an illustrative mid price ({mid['price']}).**\n\n"
            "This is the crew's judgment for a dry run, not a sourced price. A live run "
            "replaces the illustrative price with one taken from competitor pages and "
            "places it in the gap those pages leave open.\n"
        )
        plan = f"""## 5. 30-Day Launch Plan

1. **Week 1.** In {city}, talk to 15 people who match {customer}. Ask what they buy today and what they stopped reordering.
2. **Week 2.** Sell a 20-order pilot of {business} at the illustrative mid price. Use one channel only.
3. **Week 3.** Publish a rotating offer for the following week and a simple weekly subscription.
4. **Week 4.** Collect 30 reviews. Keep the parts customers praise and fix the complaint that shows up most.
"""

    sources = ["## 6. Sources", "", "Dry-run placeholders. A live run replaces each one with the page the fact came from.", ""]
    for row in rows:
        sources.append(f"- {_link(row['name'] + ' price and offer', row['url'])}")
    sources.append(f"- {_link('Illustrative review slot', _source(business + ' reviews'))}")
    if millet:
        sources.append("- Illustrative community slot: reddit.com (a live run would link the actual thread).")
        sources.append("- Illustrative social slot: instagram.com (a live run would link the actual post).")
    sources.append("")

    parts = header + table + complaints + [gap, "", positioning, plan.rstrip(), "", *sources]
    return "\n".join(parts).rstrip() + "\n"


def build_report(idea: IdeaInput) -> str:
    millet = _is_millet_sample(idea)
    rows = _millet_rows() if millet else _generic_rows(idea)
    return _render(idea, rows, millet=millet)


def _clip(text: str, limit: int = 500) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def simulate(idea: IdeaInput, publish: Publish, delay_s: float) -> str:
    """Emit the same kind of progress a live crew emits, then return the report."""
    report = build_report(idea)
    millet = _is_millet_sample(idea)
    rows = _millet_rows() if millet else _generic_rows(idea)
    names = ", ".join(row["name"] for row in rows)
    hierarchical = idea.process == "hierarchical"

    def emit(event: dict) -> None:
        publish(event)
        if delay_s:
            time.sleep(delay_s)

    emit(
        {
            "type": "status",
            "stage": "idea",
            "agent": "Crew",
            "message": f"Brief filed for {idea.idea} in {idea.city}.",
            "detail": (
                f"Target customer: {idea.target_customer}. "
                f"Process: {idea.process}. Dry run is on, so the crew is simulated."
            ),
        }
    )
    if hierarchical:
        emit(
            {
                "type": "status",
                "stage": "idea",
                "agent": "Research Manager",
                "message": "Manager is assigning the four specialists. The manager does not browse the web.",
                "detail": "Delegating research to the Market Researcher, then reviews, strategy, and the report.",
            }
        )
    emit(
        {
            "type": "tool",
            "stage": "research",
            "agent": "Market Researcher",
            "message": f"Simulated SerperDevTool search: competitors for {idea.idea} in {idea.city}.",
            "detail": "Live mode opens Serper, then ScrapeWebsiteTool on the result pages. Dry run does not call the web.",
        }
    )
    emit(
        {
            "type": "finding",
            "stage": "research",
            "agent": "Market Researcher",
            "message": f"Illustrative set of {len(rows)} competitors, with a sample price and a placeholder source each.",
            "detail": names,
        }
    )
    emit(
        {
            "type": "tool",
            "stage": "reviews",
            "agent": "Review Analyst",
            "message": "Simulated SerperDevTool and ScrapeWebsiteTool on reviews for each competitor.",
            "detail": "Looking for repeated complaints, not a single angry line.",
        }
    )
    emit(
        {
            "type": "finding",
            "stage": "reviews",
            "agent": "Review Analyst",
            "message": "Illustrative complaint pattern: the offer gets repetitive, and subscription is missing or awkward.",
            "detail": _clip(rows[0]["complaint"]),
        }
    )
    emit(
        {
            "type": "status",
            "stage": "strategy",
            "agent": "Strategy Analyst",
            "message": "No web tools for this step. Comparing the matrix and looking for the gap.",
            "detail": "The strategist only sees the research and the reviews.",
        }
    )
    positioning = "Fresh millet lunch, near offices, every day, Rs 199 per meal." if millet else (
        f"Weekly slot for {idea.target_customer} in {idea.city}, at an illustrative mid price."
    )
    emit(
        {
            "type": "finding",
            "stage": "strategy",
            "agent": "Strategy Analyst",
            "message": "Drafted a gap, a one-line positioning, and a four-week launch plan.",
            "detail": positioning,
        }
    )
    emit(
        {
            "type": "tool",
            "stage": "write",
            "agent": "Report Writer",
            "message": "Writing the six sections and saving report.md.",
            "detail": "File writer tool in live mode. Dry run writes the same filename into the run folder.",
        }
    )
    emit(
        {
            "type": "status",
            "stage": "deliver",
            "agent": "Report Writer",
            "message": "Report is ready to read, or to download as Markdown or PDF.",
            "detail": "Check the six sections and the source column before you treat any figure as fact.",
        }
    )
    return report
