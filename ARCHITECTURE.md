# Nepto Project Architecture

## Overview

Nepto is a full-stack smart trip planner focused on Nepal tourism:

- `web/` provides the React UI for trip creation, live planning progress, and itinerary display.
- `app/` provides a FastAPI backend with an agentic itinerary pipeline and SSE streaming.
- `data/` stores local tourism datasets (JSON + CSV) used for search, enrichment, and scripted mode.
- `tests/` validates backend request constraints and orchestration guardrails.

The system runs in two backend modes:

- **Live agent mode**: Uses Anthropic models for orchestration and article summarization.
- **Scripted mode**: Deterministic fallback when `ANTHROPIC_API_KEY` is not set.

## Repository Map

```text
nepto/
├── app/
│   ├── main.py            # FastAPI app, routes, SSE stream, concurrency/timeout guards
│   ├── orchestrator.py    # Lead agent loop, tool registry, itinerary validation
│   ├── subagents.py       # Parallel reader subagents with retry + semaphore
│   ├── corpus.py          # Data loading/indexing/search/fetch and enrichment indexes
│   ├── models.py          # Pydantic request/response schemas + itinerary tool schema
│   └── progress.py        # Async event bus for status/itinerary/error SSE events
├── web/
│   └── src/
│       ├── App.jsx
│       ├── components/
│       │   ├── CreateTrip.jsx
│       │   ├── Loading.jsx
│       │   └── Itinerary.jsx
│       └── lib/api.js     # POST + SSE parser
├── data/
│   ├── tourism_data.json
│   ├── tourism_data_new.json
│   ├── nepal_tourism_places.csv
│   ├── nepal_tourism_fees.csv
│   ├── nepal_tourism_events.csv
│   └── nepal_tourism_food.csv
├── tests/
│   ├── test_models.py
│   ├── test_orchestrator.py
│   └── test_main_timeout.py
├── requirements.txt
└── README.md
```

## High-Level System Diagram

```mermaid
flowchart TD
    userClient["User Client (web/src)"] --> apiServer["FastAPI (app/main.py)"]
    apiServer --> routeItinerary["POST /api/itinerary"]
    apiServer --> routeDestinations["GET /api/destinations"]
    routeItinerary --> progressBus["ProgressBus (app/progress.py)"]
    routeItinerary --> orchestrator["run_agent (app/orchestrator.py)"]
    orchestrator --> toolSearch["tool: search_travel_blogs"]
    orchestrator --> toolRead["tool: read_articles"]
    orchestrator --> toolStatus["tool: send_to_user"]
    orchestrator --> toolSubmit["tool: submit_itinerary"]
    toolSearch --> corpusSearch["corpus.search_travel_blogs"]
    toolRead --> subagents["subagents.read_articles_in_parallel"]
    subagents --> corpusFetch["corpus.fetch_article"]
    subagents --> anthropicReader["Anthropic Reader Model"]
    orchestrator --> anthropicLead["Anthropic Orchestrator Model"]
    toolSubmit --> itinerarySchema["Pydantic Itinerary Validation"]
    corpusSearch --> dataStore["Local Data Files (data/)"]
    corpusFetch --> dataStore
    progressBus --> sseStream["SSE stream response"]
    sseStream --> userClient
```

## End-to-End Request Flow

```mermaid
sequenceDiagram
    participant client as WebClient
    participant api as FastAPI_main
    participant bus as ProgressBus
    participant orch as Orchestrator
    participant corp as Corpus
    participant read as ReaderSubagents
    participant llm as AnthropicAPI

    client->>api: POST /api/itinerary (destinations, days, interests, travel_month, lodging_preference)
    api->>api: Acquire itinerary semaphore + apply request timeout
    api->>orch: run_agent(request, bus, request_id)
    orch->>corp: search_travel_blogs(destination)
    orch->>bus: status: Searching travel blogs for ...
    orch->>read: read_articles_in_parallel(urls)
    read->>corp: fetch_article(url)
    read->>bus: status: Reading {title}
    read->>llm: summarize article (live mode only)
    orch->>bus: status: Cross-referencing sources
    orch->>bus: status: Building recommendations
    orch->>orch: validate submit_itinerary against Pydantic schema
    orch->>bus: itinerary event or error event
    api-->>client: SSE events (status / itinerary / error) + keepalive pings
```

## Backend Architecture (`app/`)

- `main.py`
  - FastAPI entrypoint and route layer.
  - Applies global request controls:
    - `NEPTO_MAX_CONCURRENT_ITINERARIES`
    - `NEPTO_ITINERARY_TIMEOUT_SECONDS`
    - `NEPTO_SSE_KEEPALIVE_SECONDS`
  - Streams events as SSE and returns `X-Request-ID`.
- `orchestrator.py`
  - Runs the lead-agent tool loop with retries and per-call timeout.
  - Deduplicates URL reads and enforces URL cap (`NEPTO_TOOL_MAX_URLS`).
  - Rejects invalid progress claims and validates final itinerary shape.
- `subagents.py`
  - Runs one reader task per URL with bounded parallelism.
  - Retries reader model calls with exponential backoff.
  - Emits grounded `Reading {title}` status only after successful fetch.
- `corpus.py`
  - Builds corpus and city indexes from local files in one pass.
  - Exposes destination search and article fetch utilities.
  - Uses a shared reusable `httpx.AsyncClient` for optional live web fetch.
- `models.py`
  - Defines `ItineraryRequest`, `Itinerary`, `DayPlan`, `Spot`.
  - Provides `itinerary_tool_schema()` so tool schema and validation stay in sync.
- `progress.py`
  - Queue-backed async event bus (`status`, `itinerary`, `error`) with configurable max size.

## Frontend Architecture (`web/src/`)

- `App.jsx` orchestrates UI views (`create`, `loading`, `itinerary`) and local trip storage.
- `components/CreateTrip.jsx` collects trip inputs and sends backend payload.
- `components/Loading.jsx` renders live status lines from SSE.
- `components/Itinerary.jsx` renders returned structured itinerary.
- `lib/api.js` performs `POST /api/itinerary` and incrementally parses SSE `data:` lines.

## Data Architecture (`data/`)

- `tourism_data.json` and `tourism_data_new.json` provide base destination/place content.
- CSV files enrich planning output:
  - fees (`nepal_tourism_fees.csv`)
  - food (`nepal_tourism_food.csv`)
  - events (`nepal_tourism_events.csv`)
  - places (`nepal_tourism_places.csv`)
- `corpus.py` combines these into:
  - `CORPUS` for article-style retrieval
  - `SPOTS` for structured itinerary stops
  - city indexes (`CITY_FEES`, `CITY_FOODS`, `CITY_EVENTS`)

## Reliability and Performance Controls

- Request-level guardrails: semaphore + timeout in `main.py`.
- Tool-level guardrails: URL cap and de-duplication in `orchestrator.py`.
- Reader concurrency limit: semaphore in `subagents.py`.
- Retry/backoff:
  - orchestrator LLM calls
  - reader LLM calls
  - optional real HTTP fetches
- SSE keepalive pings prevent idle proxy disconnects.
- Request IDs provide correlation across logs and responses.

## Testing Strategy

- `test_models.py`: request schema constraints and optional fields.
- `test_orchestrator.py`: URL cap enforcement in tool handler.
- `test_main_timeout.py`: timeout path emits SSE error event.

This baseline gives a stable foundation for future work such as metrics dashboards, persistent trip storage, and deeper domain service separation.
