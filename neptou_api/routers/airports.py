"""Public endpoint — returns all airports for mobile client bulk sync."""
from __future__ import annotations

import psycopg2
import psycopg2.extras
from fastapi import APIRouter

from neptou_api.config import DATABASE_URL

router = APIRouter(tags=["airports"])


def _connect() -> psycopg2.extensions.connection:
    return psycopg2.connect(DATABASE_URL)


@router.get("/api/airports")
def get_all_airports() -> list[dict]:
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, name, iata, city, latitude, longitude
                FROM airports
                ORDER BY name
                """
            )
            return [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "iata": r.get("iata"),
                    "city": r.get("city") or "",
                    "latitude": r.get("latitude"),
                    "longitude": r.get("longitude"),
                }
                for r in cur.fetchall()
            ]
    finally:
        conn.close()
