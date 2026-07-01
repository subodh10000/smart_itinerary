"""PostgreSQL access for places data."""

from __future__ import annotations

from typing import List

import psycopg2
import psycopg2.extras
from openai import OpenAI
from supabase import create_client

from neptou_api.config import DATABASE_URL, OPENAI_API_KEY, SUPABASE_URL, SUPABASE_KEY

# Friend's Postgres DB — for places, foods, etc.
def _connect() -> psycopg2.extensions.connection:
    return psycopg2.connect(DATABASE_URL)

# Our Supabase DB — for emergency contacts RAG only
_openai = OpenAI(api_key=OPENAI_API_KEY)
_supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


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


def _embed(text: str) -> list[float]:
    """Generate embedding using OpenAI text-embedding-3-small."""
    response = _openai.embeddings.create(
        model="text-embedding-3-small",
        input=text,
    )
    return response.data[0].embedding


def search_emergency_contacts(query: str, limit: int = 5) -> list[dict]:
    """Semantic search on emergency_contacts_rag via Supabase RPC."""
    try:
        embedding = _embed(query)
        result = _supabase.rpc(
            "match_emergency_contacts",
            {
                "query_embedding": embedding,
                "match_count": limit,
            }
        ).execute()
        return result.data or []
    except Exception as e:
        print(f"search_emergency_contacts error: {e}")
        return []


def fetch_all_emergency_contacts(
    category: str | None = None,
    province: str | None = None,
    limit: int = 50,
) -> list[dict]:
    """Fetch emergency contacts with optional filters via Supabase client."""
    try:
        query = _supabase.table("emergency_contacts_rag").select(
            "organization, category, sub_category, province, district, "
            "municipality, phone, address, latitude, longitude"
        ).limit(limit)
        if category:
            query = query.ilike("category", f"%{category}%")
        if province:
            query = query.ilike("province", f"%{province}%")
        result = query.execute()
        return result.data or []
    except Exception as e:
        print(f"fetch_all_emergency_contacts error: {e}")
        return []


def search_emergency_contacts_for_chat(query: str, limit: int = 3) -> list[dict]:
    """Compact emergency contact summaries for injecting into the AI system prompt."""
    results = search_emergency_contacts(query, limit)
    return [
        {
            "organization": r.get("organization", ""),
            "category": r.get("category", ""),
            "district": r.get("district", ""),
            "phone": r.get("phone", ""),
            "rag_chunk": r.get("rag_chunk", ""),
        }
        for r in results
    ]