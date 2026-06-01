# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Neptou is a Nepal-focused AI travel companion backend. It provides a chat API (backed by Anthropic Claude) and a geohash-based location search API over a SQLite database of Nepal places.

## Setup & Running

```bash
# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip3 install -r requirements.txt

# Run development server
python3 run.py
# or directly:
uvicorn app.main:app --reload

# API docs available at http://localhost:8000/docs
```

**Required environment variable:** `ANTHROPIC_API_KEY` in `.env`. Optional: `ANTHROPIC_MODEL` (defaults to `claude-3-haiku-20240307`).

## Architecture

```
app/
  main.py           ← FastAPI app factory, CORS middleware, router registration
  db.py             ← SQLite connection helper (path resolved via pathlib to data/)
  schemas.py        ← All Pydantic models
  routes/
    chat.py         ← POST /api/chat
    map.py          ← GET /api/map/search
  services/
    llm.py          ← Anthropic client, prompt builder, JSON response parser
data/
  places_clean.db   ← Primary SQLite database (~400+ Nepal locations)
  places.json       ← Source data exports (not loaded at runtime)
  tourism_data.json
production/
  dataManager.ipynb ← ETL notebook used to build/clean the database
run.py              ← Entry point (uvicorn app.main:app)
```

### Chat flow

`POST /api/chat` accepts a message history (capped at 20 turns) plus optional `place_context` and `food_context`. `app/services/llm.py` builds a system prompt incorporating that context and instructs Claude to respond in JSON (`{ response, follow_up_questions[] }`).

### Map search

`GET /api/map/search?hash_prefix=<prefix>` queries `data/places_clean.db` table `places` (columns: `id`, `name`, `description`, `latitude`, `longitude`, `geohash`) using a `LIKE` prefix match on the geohash column.

### Database path

`app/db.py` resolves the DB path with `pathlib` relative to its own location (`../data/places_clean.db`), so it works regardless of the working directory uvicorn is started from.
