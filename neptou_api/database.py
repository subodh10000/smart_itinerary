"""PostgreSQL access for places data."""

from __future__ import annotations

from typing import List

import psycopg2
import psycopg2.extras

from neptou_api.config import DATABASE_URL


def _connect() -> psycopg2.extensions.connection:
    return psycopg2.connect(DATABASE_URL)


def fetch_all_place_names() -> List[str]:
    try:
        conn = _connect()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT name FROM places ORDER BY name")
                return [row[0] for row in cur.fetchall()]
        finally:
            conn.close()
    except Exception:
        return []


def search_places_text(query: str, limit: int) -> List[dict]:
    try:
        conn = _connect()
        try:
            q = f"%{query}%"
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT name, description, geohash
                    FROM places
                    WHERE name ILIKE %s OR description ILIKE %s
                    ORDER BY name
                    LIMIT %s
                    """,
                    (q, q, limit),
                )
                return cur.fetchall()
        finally:
            conn.close()
    except Exception:
        return []


def fetch_places_by_geohash_prefix(hash_prefix: str) -> List[dict]:
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, name, description, latitude, longitude, geohash
                FROM places
                WHERE geohash LIKE %s
                """,
                (f"{hash_prefix}%",),
            )
            return cur.fetchall()
    finally:
        conn.close()
