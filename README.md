# Grove

A founder types a business idea, a city, who the customer is, and any competitors they already know. A crew of four [CrewAI](https://docs.crewai.com) agents researches that market and writes a report the founder can read in the app, download as Markdown, or download as PDF.

The same crew works for a different idea and city without a code change. With API keys it searches the live web. Without keys, dry-run mode returns an illustrative report shaped to the brief, so you can see the format.

## Architecture

```mermaid
flowchart LR
  UI["React UI"] -->|POST /api/runs| API["FastAPI"]
  UI -->|SSE /events| API
  API --> Runner
  Runner -->|dry run| Illustrative
  Runner -->|live| Crew
  Crew --> MR["Market Researcher"]
  Crew --> RA["Review Analyst"]
  Crew --> SA["Strategy Analyst"]
  Crew --> RW["Report Writer"]
  MR --> Serper["SerperDevTool"]
  MR --> Scrape["ScrapeWebsiteTool"]
  RA --> Serper
  RA --> Scrape
  RW --> File["report.md"]
  API --> PDF["PDF download"]
```

The UI is a React + Vite desk (the Streamlit screen in the original brief is not used). It posts the brief, then listens to server-sent events for each agent step. The six-stage tracker follows the brief: Idea input, Research, Reviews, Strategy, Write, Deliver.

Live runs use `Process.sequential` by default. Each task sets `description`, `expected_output`, and `context`, and the context chain is research, then reviews, then strategy, then the report. Research and review tasks also set a Pydantic `output_pydantic` model so the later agents receive structured competitors, complaints, and the strategy brief.

Hierarchical mode is the stretch path. The same four tasks keep their descriptions, expected outputs, and context. A Research Manager (`allow_delegation=True`, no search tools) is passed as `manager_agent` and assigns each task. The manager is not in the worker list.

LangChain audits every finished report. `MarkdownHeaderTextSplitter` plus a `RunnableLambda` checks that all six sections are present, the competitor table has at least three rows, and prices link out. That audit is shown above the report. The crew itself calls the OpenAI API through CrewAI's LLM (`openai/gpt-4o-mini` by default).

| Agent | Does this | Tools |
| --- | --- | --- |
| Market Researcher | Finds 3 to 5 real competitors with price, offer, and channel | SerperDevTool, ScrapeWebsiteTool |
| Review Analyst | Finds what customers like and complain about for each competitor | SerperDevTool, ScrapeWebsiteTool |
| Strategy Analyst | Builds the comparison, names the gap, suggests a price and positioning | None. It only reasons over the first two agents |
| Report Writer | Writes the founder report as its final answer. The app saves `report.md` | None |
| Research Manager | Hierarchical mode only. Delegates and sends work back when a price has no source | None |

The report always has these six sections:

1. Key Competitors, as a table
2. What Customers Complain About
3. Market Gap
4. Recommended Positioning, one sentence with a price
5. 30-Day Launch Plan
6. Sources

In a live run, every price and claim has to link back to the page it came from. The report task has a guardrail that sends the draft back when a section or a link is missing. If the retries still fail, the app saves the best draft and shows that warning on the report check.

## Setup

Python 3.12 and Node 22. From the repo root:

```bash
python3 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r backend/requirements.txt
cp backend/.env.example backend/.env
```

`backend/.env.example` lists `OPENAI_API_KEY` and `SERPER_API_KEY`. Leave them empty to stay in dry-run mode. A Serper key comes from [serper.dev](https://serper.dev).

```bash
# terminal 1
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload --port 8000

# terminal 2
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173. The Vite dev server proxies `/api` to the backend.

### Docker

```bash
export OPENAI_API_KEY=...
export SERPER_API_KEY=...
docker compose up --build
```

The UI is on port 5173 and the API on port 8000. Omit the keys and turn on dry run in the form.

## Dry run and live research

The form defaults to a live run when both keys are set, and locks dry run on when they are not. Dry run does not call OpenAI or Serper. It still walks the six stages, names the agent that would be working, and writes `report.md` plus a PDF under `backend/data/runs/<id>/`.

Figures in a dry run are labeled illustrative. A different idea, city, customer, or known-competitor list changes the report. The millet brief below uses the assignment's sample competitor set so the format is easy to compare. Any other brief is filled from what you typed.

Run the tests (they do not call the network):

```bash
cd backend
source .venv/bin/activate
pytest
```

## Sample input

```json
{
  "idea": "Healthy millet meal boxes delivered for lunch",
  "city": "Coimbatore",
  "target_customer": "Office workers, age 25 to 40",
  "known_competitors": [],
  "process": "sequential",
  "dry_run": true
}
```

The button labeled "Use the millet example" fills this brief. Try something else, for example a sourdough subscription in Pune with competitors you name, and switch the process to Hierarchical. No code change is required.

## Sample output

This is the dry-run report for the sample brief. Prices and links are illustrative, matching the assignment's example (GreenBowl, MilletBite, FitPlate), not a live crawl.

```markdown
# Competitor Report: Healthy millet meal boxes delivered for lunch, Coimbatore

## 1. Key Competitors

| Competitor | Price | Offer | Channel | Strength | Weakness | Source |
| --- | --- | --- | --- | --- | --- | --- |
| GreenBowl Coimbatore | Rs 180 | 5 millet meals a week | Swiggy, own app | Strong brand | Same menu daily | source page |
| MilletBite Foods | Rs 150 | Breakfast bowls | WhatsApp order | Low price | Unreliable delivery | source page |
| FitPlate Express | Rs 240 | High protein millet bowls | Own app | Calorie tracking | Expensive | source page |

## 2. What Customers Complain About

GreenBowl Coimbatore: same menu every day, gets boring in a week.
MilletBite Foods: delivery timing is unreliable, and the menu repeats.
FitPlate Express: no monthly subscription, and the price feels high for a daily lunch.
Pattern: nobody offers a rotating weekly menu with a monthly office subscription.

## 3. Market Gap

No one in this illustrative set offers a rotating weekly menu with a monthly office subscription under Rs 200 per meal.

## 4. Recommended Positioning

Fresh millet lunch, near offices, every day, Rs 199 per meal.

## 5. 30-Day Launch Plan

1. Week 1. Tie up with 12 pickup points in Coimbatore that office workers already pass.
2. Week 2. Run a 30-meal pilot of a rotating menu at Rs 199.
3. Week 3. Open a monthly subscription page and publish next week's menu.
4. Week 4. Collect 30 reviews and drop any dish that shows up in the "same menu" complaint.

## 6. Sources

Each price in the real file is a markdown link. Dry-run links point at example.com placeholders. A live run replaces them with the page the fact came from, including review and social pages when those are where the claim was found.
```

A live report keeps this shape. The numbers come from pages the researcher and the review analyst opened, and the strategy analyst does not browse the web.

## Done checklist

- [x] Four agents with clearly different roles, goals, and backstories
- [x] Every task has a description, an expected output, and a context list
- [x] At least 3 competitors, each with a price and at least one source link (enforced by the research model, the report guardrail, and the audit; dry run always produces them)
- [x] Report contains all 6 sections and is saved to `report.md`
- [x] The app shows which agent is working, and what it found, while the crew runs
- [x] Works for a different idea and city without changing any code
- [x] Stretch: hierarchical process with a Research Manager

## Layout

```
backend/app/main.py           API, SSE, downloads
backend/app/crew_builder.py   agents, tasks, sequential and hierarchical crews
backend/app/prompts.py        roles, goals, backstories, task copy
backend/app/dry_run.py        illustrative run for any brief
backend/app/report_audit.py   LangChain section and source check
backend/app/pdf_export.py     Markdown to PDF
frontend/src                  React desk: form, tracker, live progress, report
```

Screenshots of the desk, a run in progress, and two finished reports are in `docs/screenshots/`.
