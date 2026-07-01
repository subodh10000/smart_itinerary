# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository. (`AGENTS.md` is a symlink to this file — edit here only.)

## Project Overview

Neptou is a Nepal-focused AI travel companion backend. It provides a chat API (backed by Anthropic Claude), geohash-based location search, full-text place search, AI recommendations, itinerary optimization, and an authenticated admin CRUD API — all backed by a Supabase (PostgreSQL) database.

## Setup & Running

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn neptou_api.main:app --reload --host 0.0.0.0 --port 8000
# or: python3 run.py
# API docs: http://localhost:8000/docs
```

**Required `.env` keys:**
- `ANTHROPIC_API_KEY` — Claude API key
- `DATABASE_URL` — Supabase PostgreSQL connection string (e.g. `postgresql://...`)
- `ADMIN_SECRET_KEY` — JWT signing secret for admin tokens
- `ANTHROPIC_MODEL` (optional) — defaults to `claude-haiku-4-5` (`DEFAULT_MODEL` in `llm.py`)

**Optional `.env` keys:**
- `ADMIN_SETUP_SECRET` — gate for `POST /admin/register`. **Registration is DISABLED (403) unless this is set.** When set, `/admin/register` requires the caller to pass a matching `setup_secret`. There is no open first-run window; create the first admin by setting this secret, registering, then (optionally) unsetting it.
- `OPENAI_API_KEY` — enables emergency-contacts RAG (embeddings). Currently unused/disabled in `database.py`; app boots without it.
- `APP_TOKEN` — if set, iOS clients must send it as `X-App-Token` (skipped when unset).

The app fails fast at startup if any *required* key is missing (`config.validate_required_env()`).

## Docker

```bash
docker build -t neptou-api .
docker run -p 8000:8000 \
  -e ANTHROPIC_API_KEY=... \
  -e DATABASE_URL=... \
  -e ADMIN_SECRET_KEY=... \
  neptou-api
```

## Architecture

```
neptou_api/
  main.py             ← app factory, env validation, CORS allowlist, router registration
  config.py           ← loads .env, DATABASE_URL, validate_required_env()
  database.py         ← psycopg2 helpers for places (search, geohash, list)
  schemas.py          ← Pydantic models
  auth.py             ← JWT creation/validation, admin table init
  llm.py              ← Anthropic client: chat, recommendations, itinerary-optimize
  ratelimit.py        ← slowapi limiter (10/min per IP on the 3 LLM endpoints)
  routers/
    health.py         ← GET /health (checks DB; 503 when unreachable)
    places.py         ← GET /api/places (public bulk sync for iOS)
    airports.py       ← GET /api/airports (public bulk sync for iOS)
    divisions.py      ← GET /api/divisions (public bulk sync for iOS; districts + nearest_airport_id)
    routes.py         ← GET /api/routes (public bulk sync for iOS; district travel-edge graph)
    chat.py           ← POST /api/chat
    search.py         ← POST /api/search
    map_search.py     ← GET /api/map/search
    recommendations.py← POST /api/recommendations
    optimize.py       ← POST /api/optimize-itinerary
    admin_auth.py     ← POST /admin/login, /admin/logout, /admin/register, GET /admin/status
    admin_places.py   ← GET/POST /admin/places, GET/PUT/DELETE /admin/places/{id}
    admin_divisions.py← GET/POST /admin/divisions, GET/PUT/DELETE /admin/divisions/{id}
    admin_foods.py    ← GET/POST /admin/foods, GET/PUT/DELETE /admin/foods/{id}
    admin_emergency_contacts.py ← GET/POST /admin/emergency-contacts, GET/PUT/DELETE /admin/emergency-contacts/{id}
production/
  dataManager.ipynb   ← ETL notebook used to build/clean the database (gitignored)
run.py                ← entry point (python3 run.py)
```

## Database

The backend uses **Supabase (PostgreSQL)**, configured via the `DATABASE_URL` env var. There is no SQLite at runtime.

Legacy SQLite exports (`places_clean.db`, `places.json`, etc.) were moved to `NeptouAll/data/` — outside this git repo — for reference only.

Key tables:
- `places` — all Nepal locations (name, coordinates, geohash, category, etc.)
- `place_divisions` — geographic hierarchy (country → state → district → municipality); `nearest_airport_id` FK → `airports`
- `airports` — Nepal airports (name, iata, city, latitude, longitude); seeded via SQL, not auto-created
- `routes` — directed travel edges between districts (`from/to_division_id`, `mode`, `duration_minutes`, `seasonal`); the iOS optimizer runs shortest-path over these; seeded via SQL
- `foods` — Nepali cuisine entries (name, category, image, region, vegetarian flag)
- `emergency_contacts` — verified safety/emergency numbers (name, phone, category, languages, 24/7 flag, verification date)
- `admin_users` — admin accounts (created via `/admin/register`, protected by bearer token)

The `foods` and `emergency_contacts` tables are auto-created on app start via `init_foods_table()` / `init_emergency_contacts_table()` in their respective routers — same pattern as `init_admin_table()`.

## Admin API

All `/admin/*` routes (except `/admin/login`, `/admin/register`) require a `Bearer <token>` header. Tokens are issued by `POST /admin/login` and are JWT-signed with `ADMIN_SECRET_KEY`.

| Route | Description |
|---|---|
| `POST /admin/login` | Returns JWT token |
| `POST /admin/register` | Create admin account (first-time setup) |
| `GET /admin/status` | Check if any admin exists |
| `GET /admin/places` | List places (filterable by name, country, state, district, municipality) |
| `POST /admin/places` | Create a place |
| `PUT /admin/places/{id}` | Update a place |
| `DELETE /admin/places/{id}` | Delete a place |
| `GET /admin/divisions` | List all place divisions |
| `POST /admin/divisions` | Create a division |
| `PUT /admin/divisions/{id}` | Update a division |
| `DELETE /admin/divisions/{id}` | Delete a division |
| `GET /admin/foods` | List foods (filter by `name`, `category`) |
| `POST /admin/foods` | Create a food |
| `PUT /admin/foods/{id}` | Update a food |
| `DELETE /admin/foods/{id}` | Delete a food |
| `GET /admin/emergency-contacts` | List emergency contacts (filter by `name`, `category`) |
| `POST /admin/emergency-contacts` | Create a contact |
| `PUT /admin/emergency-contacts/{id}` | Update a contact |
| `DELETE /admin/emergency-contacts/{id}` | Delete a contact |

## Deployment (Render)

Live at: `https://neptou-backend-5v5u.onrender.com`

- Render auto-deploys from `github.com/Neptou/Neptou_BackEnd` on push to `main`
- Free tier **spins down after ~15 min of inactivity** — first request after sleep takes 30–60 s
- If a deploy seems stale (endpoints missing), trigger a manual redeploy from the Render dashboard
- Check registered routes: `curl https://neptou-backend-5v5u.onrender.com/openapi.json | python3 -c "import json,sys; [print(k) for k in json.load(sys.stdin)['paths']]"`

### Conventions

- **CORS** is an allowlist (`ALLOWED_ORIGINS` in `main.py`): GitHub Pages + localhost:3000. Add new web origins there.
- **Blocking DB code stays off the event loop**: DB-only routes are plain `def` (FastAPI threadpools them); async routes wrap psycopg2 calls in `run_in_threadpool`.
- **LLM routes** are rate-limited (`@limiter.limit(LLM_RATE_LIMIT)`, handler needs a `request: Request` param) and return 502 on LLM failure instead of an unhandled 500.
- **Dependencies are pinned** in `requirements.txt` — bump a pin, reinstall in a fresh venv, smoke-test, redeploy.

### Key flows

**Chat** (`POST /api/chat`): accepts history (capped at 20 turns) + optional `place_context`/`food_context`. `llm.py` builds a system prompt with that context and instructs Claude to return `{ response, follow_up_questions[] }` as JSON.

**Recommendations** (`POST /api/recommendations`): fetches all place names from the DB, passes them + traveler profile to Claude, which returns the top 7 ranked places with `match_score` and `is_hidden_gem`.

**Optimize itinerary** (`POST /api/optimize-itinerary`): sends the full itinerary to Claude to reorder activities within each day to minimize travel time.

**Map search** (`GET /api/map/search?hash_prefix=`): prefix-match on `geohash` column.

**Text search** (`POST /api/search`): `ILIKE` match on `name` and `description` columns.

**Bulk sync** (`GET /api/places`, `GET /api/airports`, `GET /api/divisions`, `GET /api/routes`): public, unauthenticated reads the iOS app pulls on startup. Plain `def` (threadpooled). The client joins places → `division_id` → divisions → `nearest_airport_id` → airports locally, and builds a district graph from `routes` for shortest-path travel costs (no server-side relational logic).
