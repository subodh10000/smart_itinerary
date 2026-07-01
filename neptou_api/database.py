"""PostgreSQL access for places data."""

from __future__ import annotations

from typing import List

import psycopg2
import psycopg2.extras
# RAG semantic search uses OpenAI embeddings — TEMPORARILY DISABLED until the
# OPENAI_API_KEY is provisioned (see the re-enable checklist below).
# from openai import OpenAI

from neptou_api.config import DATABASE_URL, OPENAI_API_KEY

# Single Postgres DB (our Supabase) — places, foods, emergency contacts, everything.
def _connect() -> psycopg2.extensions.connection:
    return psycopg2.connect(DATABASE_URL)

# ---------------------------------------------------------------------------
# RAG (OpenAI embeddings) — DISABLED until OPENAI_API_KEY is available.
# To re-enable once the key is set in Render:
#   1. Uncomment `from openai import OpenAI` above.
#   2. Uncomment the `_openai = OpenAI(...)` line below and delete `_openai = None`.
#   3. Uncomment the body of embed_for_storage().
#   4. Uncomment the body of search_emergency_contacts().
#   5. Uncomment the embed-on-write lines in routers/admin_emergency_contacts.py.
#
# WARNING when re-enabling: do NOT construct the client at module import time
# like the line below. `import database` runs before main.py calls
# config.validate_required_env(), so `OpenAI(api_key=OPENAI_API_KEY)` with an
# unset key raises at import and masks the clean "missing env var" error. Prefer
# lazy construction inside _embed() (build/cache the client on first use), or
# gate it on `if OPENAI_API_KEY:` so a missing key degrades instead of crashing.
# ---------------------------------------------------------------------------
# _openai = OpenAI(api_key=OPENAI_API_KEY)
_openai = None  # interim: no embedding client until the key arrives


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
    if _openai is None:
        raise RuntimeError("OPENAI_API_KEY not set — embedding unavailable")
    response = _openai.embeddings.create(
        model="text-embedding-3-small",
        input=text,
    )
    return response.data[0].embedding


def _vector_literal(embedding: list[float]) -> str:
    """pgvector accepts a bracketed, comma-separated string cast to ::vector."""
    return "[" + ",".join(str(float(x)) for x in embedding) + "]"


def embedding_enabled() -> bool:
    """True once an OpenAI key is configured (semantic search + embed-on-write)."""
    return _openai is not None


def embed_for_storage(text: str) -> str | None:
    """Return a pgvector literal for `text`, or None when embedding is disabled.

    DISABLED until OPENAI_API_KEY is available — always returns None, so admin
    writes store a NULL embedding for now. Re-enable by uncommenting the body.
    """
    return None
    # if _openai is None or not (text and text.strip()):
    #     return None
    # return _vector_literal(_embed(text))


_EMERGENCY_COLUMNS = (
    "organization, category, sub_category, province, district, "
    "municipality, phone, address, latitude, longitude, rag_chunk"
)


def search_emergency_contacts(query: str, limit: int = 5) -> list[dict]:
    """Semantic (pgvector) search on emergency_contacts_rag in the main DB.

    DISABLED until OPENAI_API_KEY is available — returns nothing for now
    (semantic search must embed the query). Admin list/get/create/update/delete
    are plain SQL and work regardless. Re-enable by uncommenting the body below.
    """
    return []
    # if _openai is None:
    #     return []
    # try:
    #     embedding = _vector_literal(_embed(query))
    #     conn = _connect()
    #     try:
    #         with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
    #             cur.execute(
    #                 f"""
    #                 SELECT {_EMERGENCY_COLUMNS}
    #                 FROM emergency_contacts_rag
    #                 WHERE embedding IS NOT NULL
    #                 ORDER BY embedding <=> %s::vector
    #                 LIMIT %s
    #                 """,
    #                 (embedding, limit),
    #             )
    #             return [dict(r) for r in cur.fetchall()]
    #     finally:
    #         conn.close()
    # except Exception as e:
    #     print(f"search_emergency_contacts error: {e}")
    #     return []


def fetch_all_emergency_contacts(
    category: str | None = None,
    province: str | None = None,
    limit: int = 50,
) -> list[dict]:
    """Fetch emergency contacts with optional filters from the main DB."""
    try:
        conditions, params = [], []
        if category:
            conditions.append("category ILIKE %s")
            params.append(f"%{category}%")
        if province:
            conditions.append("province ILIKE %s")
            params.append(f"%{province}%")
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        params.append(limit)

        conn = _connect()
        try:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    f"""
                    SELECT organization, category, sub_category, province, district,
                           municipality, phone, address, latitude, longitude
                    FROM emergency_contacts_rag
                    {where}
                    ORDER BY organization
                    LIMIT %s
                    """,
                    params,
                )
                return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()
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