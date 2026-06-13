"""Public read-only foods endpoint — no auth required."""

from __future__ import annotations

from typing import Optional

import psycopg2
import psycopg2.extras
from fastapi import APIRouter, Query

from neptou_api.config import DATABASE_URL

router = APIRouter(prefix="/api/foods", tags=["foods"])


def _connect() -> psycopg2.extensions.connection:
    return psycopg2.connect(DATABASE_URL)


@router.get("")
def list_foods(
    category: Optional[str] = Query(default=None),
    region: Optional[str] = Query(default=None),
    is_vegetarian: Optional[bool] = Query(default=None),
    limit: int = Query(default=200, le=500),
):
    conditions, params = [], []
    if category:
        conditions.append("category ILIKE %s")
        params.append(f"%{category}%")
    if region:
        conditions.append("region ILIKE %s")
        params.append(f"%{region}%")
    if is_vegetarian is not None:
        conditions.append("is_vegetarian = %s")
        params.append(is_vegetarian)

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    params.append(limit)

    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                f"""
                SELECT id, name, name_nepali, description, category,
                       image_url, image_name, image_author, image_license, image_source_url,
                       is_vegetarian, region
                FROM foods
                {where}
                ORDER BY category NULLS LAST, name
                LIMIT %s
                """,
                params,
            )
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()
