"""Public endpoint — returns all place divisions (districts) for mobile client sync.

Mirrors /api/places: a thin public read the iOS app pulls on startup. The
client joins divisions -> nearest_airport_id against /api/airports locally.
"""
from __future__ import annotations

import psycopg2
import psycopg2.extras
from fastapi import APIRouter

from neptou_api.config import DATABASE_URL

router = APIRouter(tags=["divisions"])


def _connect() -> psycopg2.extensions.connection:
    return psycopg2.connect(DATABASE_URL)


@router.get("/api/divisions")
def get_all_divisions() -> list[dict]:
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, country, state, district, municipality, nearest_airport_id
                FROM place_divisions
                ORDER BY state, district, municipality
                """
            )
            return [
                {
                    "id": r["id"],
                    "country": r.get("country") or "",
                    "state": r.get("state") or "",
                    "district": r.get("district") or "",
                    "municipality": r.get("municipality"),
                    "nearest_airport_id": r.get("nearest_airport_id"),
                }
                for r in cur.fetchall()
            ]
    finally:
        conn.close()
