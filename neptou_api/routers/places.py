"""Public endpoint — returns all places for mobile client bulk sync."""
from __future__ import annotations

import psycopg2
import psycopg2.extras
from fastapi import APIRouter

from neptou_api.config import DATABASE_URL

router = APIRouter(tags=["places"])

_VALID_CATEGORIES = {"temple", "culture", "nature", "food", "trek", "viewpoint", "unclassified"}

def _normalize_category(raw: str | None) -> str:
    """Map DB category strings to the set iOS recognises. Falls back to 'culture'."""
    if not raw:
        return "culture"
    v = raw.strip().lower()
    # Common aliases that arrive from old data
    if v in ("religious", "stupa", "monastery"):
        return "temple"
    if v in ("cultural", "museum", "heritage", "durbar", "palace"):
        return "culture"
    if v in ("park", "national_park", "wildlife"):
        return "nature"
    if v in ("restaurant", "cuisine", "market"):
        return "food"
    if v in ("adventure", "mountain", "trekking"):
        return "trek"
    if v in ("scenic", "hill_station"):
        return "viewpoint"
    return v if v in _VALID_CATEGORIES else "culture"


def _connect() -> psycopg2.extensions.connection:
    return psycopg2.connect(DATABASE_URL)


@router.get("/api/places")
def get_all_places() -> list[dict]:
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT
                    p.id, p.name, p.name_nepali, p.description, p.category,
                    p.latitude, p.longitude,
                    p.is_hidden_gem, p.tips, p.rating,
                    p.review_count, p.opening_hours, p.entry_fee,
                    p.image_url,
                    p.image_author, p.image_license, p.image_source_url,
                    COALESCE(d.district, d.municipality, d.state, '') AS area
                FROM places p
                LEFT JOIN place_divisions d ON p.division_id = d.id
                ORDER BY p.name
            """)
            result = []
            for row in cur.fetchall():
                r = dict(row)
                place: dict = {
                    "id": r["id"],
                    "name": r["name"],
                    "name_nepali": r.get("name_nepali") or "",
                    "description": r.get("description") or "",
                    "category": _normalize_category(r.get("category")),
                    "latitude": r.get("latitude"),
                    "longitude": r.get("longitude"),
                    "location": {"area": r.get("area") or ""},
                    "is_hidden_gem": bool(r.get("is_hidden_gem")),
                    "tags": ["hidden_gem"] if r.get("is_hidden_gem") else [],
                    "tips": r.get("tips") or [],
                    "rating": r["rating"] if r.get("rating") is not None else 3.0,
                    "review_count": r["review_count"] if r.get("review_count") is not None else 0,
                    "opening_hours": r.get("opening_hours"),
                    "entry_fee": r.get("entry_fee"),
                    "image_url": r.get("image_url"),
                    "image_author": r.get("image_author"),
                    "image_license": r.get("image_license"),
                    "image_source_url": r.get("image_source_url"),
                }
                result.append(place)
            return result
    finally:
        conn.close()
