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
                    SELECT p.name, p.description, p.geohash,
                           d.country, d.state, d.district, d.municipality
                    FROM places p
                    LEFT JOIN place_divisions d ON p.division_id = d.id
                    WHERE p.name ILIKE %s OR p.description ILIKE %s
                       OR d.country ILIKE %s OR d.state ILIKE %s
                       OR d.district ILIKE %s OR d.municipality ILIKE %s
                    ORDER BY p.name
                    LIMIT %s
                    """,
                    (q, q, q, q, q, q, limit),
                )
                return cur.fetchall()
        finally:
            conn.close()
    except Exception:
        return []


def fetch_all_places() -> List[dict]:
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                "SELECT id, name, description, latitude, longitude, geohash FROM places ORDER BY name"
            )
            return cur.fetchall()
    finally:
        conn.close()


def search_places_for_chat(query: str, limit: int = 3) -> List[dict]:
    """Compact place summaries for injecting into the AI system prompt."""
    try:
        conn = _connect()
        try:
            q = f"%{query}%"
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT p.name, p.description, p.category,
                           p.rating, p.opening_hours, p.entry_fee,
                           d.district
                    FROM places p
                    LEFT JOIN place_divisions d ON p.division_id = d.id
                    WHERE p.name ILIKE %s OR p.description ILIKE %s
                    ORDER BY p.name
                    LIMIT %s
                    """,
                    (q, q, limit),
                )
                return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()
    except Exception:
        return []


def search_foods_for_chat(query: str, limit: int = 3) -> List[dict]:
    """Compact food summaries for injecting into the AI system prompt."""
    try:
        conn = _connect()
        try:
            q = f"%{query}%"
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT name, description, category, region, is_vegetarian
                    FROM foods
                    WHERE name ILIKE %s OR description ILIKE %s
                    ORDER BY name
                    LIMIT %s
                    """,
                    (q, q, limit),
                )
                return [dict(r) for r in cur.fetchall()]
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
