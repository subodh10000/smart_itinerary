"""Public endpoint — returns the travel-route graph for mobile client sync.

Edges between districts (place_divisions). The iOS app builds a graph and runs
shortest-path locally to cost trips; see Neptou TripPlanner/RouteOptimizer.
"""
from __future__ import annotations

import psycopg2
import psycopg2.extras
from fastapi import APIRouter

from neptou_api.config import DATABASE_URL

router = APIRouter(tags=["routes"])


def _connect() -> psycopg2.extensions.connection:
    return psycopg2.connect(DATABASE_URL)


@router.get("/api/routes")
def get_all_routes() -> list[dict]:
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, from_division_id, to_division_id, mode,
                       distance_km, duration_minutes, seasonal, notes
                FROM routes
                ORDER BY from_division_id, to_division_id, mode
                """
            )
            return [
                {
                    "id": r["id"],
                    "from_division_id": r["from_division_id"],
                    "to_division_id": r["to_division_id"],
                    "mode": r.get("mode") or "road",
                    "distance_km": r.get("distance_km"),
                    "duration_minutes": r.get("duration_minutes"),
                    "seasonal": bool(r.get("seasonal")),
                    "notes": r.get("notes"),
                }
                for r in cur.fetchall()
            ]
    finally:
        conn.close()
