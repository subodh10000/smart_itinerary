import asyncio
import sqlite3
import threading
import time
import hashlib
import json
from pathlib import Path
ITINERARY_CACHE_TTL_SECONDS = 7 * 24 * 3600  # 7 days
CACHE_DB_PATH = str(Path(__file__).parent.parent / "app_cache.db")
ARTICLE_CACHE_TTL_SECONDS = 30 * 24 * 3600  # 30 days

_write_lock = threading.Lock()
_conn: sqlite3.Connection | None = None


def _get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(CACHE_DB_PATH, check_same_thread=False)
        _conn.execute(
            "CREATE TABLE IF NOT EXISTS article_summaries ("
            "url TEXT PRIMARY KEY, title TEXT, summary TEXT, created_at REAL)"
        )
        _conn.execute(
            "CREATE TABLE IF NOT EXISTS itineraries ("
            "cache_key TEXT PRIMARY KEY, payload_json TEXT, created_at REAL)"
        )
        _conn.commit()
    return _conn
def _sync_get_article(url: str) -> dict | None:
    with _write_lock:
        row = _get_conn().execute(
            "SELECT title, summary, created_at FROM article_summaries WHERE url = ?",
            (url,),
        ).fetchone()
    if row is None:
        return None
    title, summary, created_at = row
    if (time.time() - created_at) > ARTICLE_CACHE_TTL_SECONDS:
        return None
    return {"title": title, "summary": summary}


def _sync_set_article(url: str, title: str, summary: str) -> None:
    with _write_lock:
        conn = _get_conn()
        conn.execute(
            "INSERT OR REPLACE INTO article_summaries (url, title, summary, created_at) "
            "VALUES (?, ?, ?, ?)",
            (url, title, summary, time.time()),
        )
        conn.commit()

def itinerary_cache_key(req) -> str:
    payload = {
        "destinations": sorted(d.casefold() for d in req.destinations),
        "days": req.days,
        "interests": sorted(i.casefold() for i in req.interests),
        "travel_month": (req.travel_month or "").casefold(),
        "lodging_preference": (req.lodging_preference or "").casefold(),
    }
    blob = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()




def _sync_get_itinerary(cache_key: str) -> dict | None:
    with _write_lock:
        row = _get_conn().execute(
            "SELECT payload_json, created_at FROM itineraries WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
    if row is None:
        return None
    payload_json, created_at = row
    if (time.time() - created_at) > ITINERARY_CACHE_TTL_SECONDS:
        return None
    return json.loads(payload_json)


def _sync_set_itinerary(cache_key: str, payload: dict) -> None:
    with _write_lock:
        conn = _get_conn()
        conn.execute(
            "INSERT OR REPLACE INTO itineraries (cache_key, payload_json, created_at) "
            "VALUES (?, ?, ?)",
            (cache_key, json.dumps(payload), time.time()),
        )
        conn.commit()


async def get_cached_itinerary(cache_key: str) -> dict | None:
    return await asyncio.to_thread(_sync_get_itinerary, cache_key)


async def set_cached_itinerary(cache_key: str, payload: dict) -> None:
    await asyncio.to_thread(_sync_set_itinerary, cache_key, payload)

async def get_article_summary(url: str) -> dict | None:
    return await asyncio.to_thread(_sync_get_article, url)


async def set_article_summary(url: str, title: str, summary: str) -> None:
    await asyncio.to_thread(_sync_set_article, url, title, summary) 