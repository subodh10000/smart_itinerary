# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Neptou is a Nepal-focused AI travel companion backend. It provides a chat API (backed by Anthropic Claude), geohash-based location search, full-text place search, AI recommendations, and itinerary optimization — all over a SQLite database of Nepal places.

## Setup & Running

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn neptou_api.main:app --reload --host 0.0.0.0 --port 8000
# or: python3 run.py
# API docs: http://localhost:8000/docs
```

**Required:** `ANTHROPIC_API_KEY` in `.env`. Optional: `ANTHROPIC_MODEL` (default `claude-3-haiku-20240307`), `PLACES_DB_PATH` (default `data/places_clean.db`).

## Docker

```bash
docker build -t neptou-api .
docker run -p 8000:8000 -e ANTHROPIC_API_KEY=... neptou-api
```

## Architecture

```
neptou_api/
  main.py             ← app factory, CORS, router registration
  config.py           ← PLACES_DB_PATH (env override or data/places_clean.db)
  database.py         ← SQLite helpers: fetch_all_place_names, search_places_text, fetch_places_by_geohash_prefix
  schemas.py          ← all Pydantic models
  llm.py              ← Anthropic client; chat, recommendations, and itinerary-optimize functions
  routers/
    health.py         ← GET /health
    chat.py           ← POST /api/chat
    search.py         ← POST /api/search
    map_search.py     ← GET /api/map/search
    recommendations.py← POST /api/recommendations
    optimize.py       ← POST /api/optimize-itinerary
data/
  places_clean.db     ← primary SQLite database (~400+ Nepal locations)
  places.json         ← source data exports (not loaded at runtime)
production/
  dataManager.ipynb   ← ETL notebook used to build/clean the database
run.py                ← entry point (python3 run.py)
```

### Key flows

**Chat** (`POST /api/chat`): accepts history (capped at 20 turns) + optional `place_context`/`food_context`. `llm.py` builds a system prompt with that context and instructs Claude to return `{ response, follow_up_questions[] }` as JSON.

**Recommendations** (`POST /api/recommendations`): fetches all place names from the DB, passes them + the traveler profile to Claude, which returns the top 7 ranked places with `match_score` and `is_hidden_gem`.

**Optimize itinerary** (`POST /api/optimize-itinerary`): sends the full itinerary to Claude to reorder activities within each day to minimize travel time.

**Map search** (`GET /api/map/search?hash_prefix=`): prefix-match on `geohash` column in SQLite.

**Text search** (`POST /api/search`): `LIKE` match on `name` and `description` columns.

### Database path resolution

`config.py` resolves the DB via `PLACES_DB_PATH` env var, falling back to `<repo_root>/data/places_clean.db`. Docker deployments can mount a volume and set `PLACES_DB_PATH=/data/places_clean.db`.
