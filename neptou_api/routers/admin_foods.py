"""Admin CRUD for foods — requires Bearer token from admin login."""

from __future__ import annotations

import uuid
from typing import Optional

import psycopg2
import psycopg2.extras
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from neptou_api import auth
from neptou_api.config import DATABASE_URL

router = APIRouter(prefix="/admin/foods", tags=["admin-foods"])
bearer = HTTPBearer()


def _connect() -> psycopg2.extensions.connection:
    return psycopg2.connect(DATABASE_URL)


def init_foods_table() -> None:
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS foods (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    name_nepali TEXT,
                    description TEXT,
                    category TEXT,
                    image_url TEXT,
                    image_name TEXT,
                    image_author TEXT,
                    image_license TEXT,
                    image_source_url TEXT,
                    is_vegetarian BOOLEAN DEFAULT FALSE,
                    region TEXT,
                    created_at TIMESTAMP DEFAULT NOW()
                )
            """)
            # Add columns for existing tables that predate this migration
            for col, typedef in [
                ("image_author", "TEXT"),
                ("image_license", "TEXT"),
                ("image_source_url", "TEXT"),
            ]:
                cur.execute(
                    f"ALTER TABLE foods ADD COLUMN IF NOT EXISTS {col} {typedef}"
                )
        conn.commit()
    finally:
        conn.close()


def require_admin(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    username = auth.decode_token(credentials.credentials)
    if not username:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return username


class FoodIn(BaseModel):
    name: str
    name_nepali: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    image_url: Optional[str] = None
    image_name: Optional[str] = None
    image_author: Optional[str] = None
    image_license: Optional[str] = None
    image_source_url: Optional[str] = None
    is_vegetarian: bool = False
    region: Optional[str] = None


@router.get("")
def list_foods(
    admin: str = Depends(require_admin),
    name: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    region: Optional[str] = Query(default=None),
    is_vegetarian: Optional[bool] = Query(default=None),
    limit: int = Query(default=200, le=500),
):
    conditions, params = [], []
    if name:
        conditions.append("name ILIKE %s")
        params.append(f"%{name}%")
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


@router.get("/{food_id}")
def get_food(food_id: str, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT * FROM foods WHERE id = %s", (food_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Food not found")
            return dict(row)
    finally:
        conn.close()


@router.post("")
def create_food(food: FoodIn, admin: str = Depends(require_admin)):
    new_id = str(uuid.uuid4())
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO foods (id, name, name_nepali, description, category, "
                "image_url, image_name, image_author, image_license, image_source_url, "
                "is_vegetarian, region) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    new_id,
                    food.name,
                    food.name_nepali,
                    food.description,
                    food.category,
                    food.image_url,
                    food.image_name,
                    food.image_author,
                    food.image_license,
                    food.image_source_url,
                    food.is_vegetarian,
                    food.region,
                ),
            )
        conn.commit()
        return {"id": new_id, **food.model_dump()}
    finally:
        conn.close()


@router.put("/{food_id}")
def update_food(food_id: str, food: FoodIn, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM foods WHERE id = %s", (food_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Food not found")
            cur.execute(
                "UPDATE foods SET name=%s, name_nepali=%s, description=%s, category=%s, "
                "image_url=%s, image_name=%s, image_author=%s, image_license=%s, image_source_url=%s, "
                "is_vegetarian=%s, region=%s "
                "WHERE id=%s",
                (
                    food.name,
                    food.name_nepali,
                    food.description,
                    food.category,
                    food.image_url,
                    food.image_name,
                    food.image_author,
                    food.image_license,
                    food.image_source_url,
                    food.is_vegetarian,
                    food.region,
                    food_id,
                ),
            )
        conn.commit()
        return {"id": food_id, **food.model_dump()}
    finally:
        conn.close()


@router.delete("/{food_id}")
def delete_food(food_id: str, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM foods WHERE id = %s", (food_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Food not found")
            cur.execute("DELETE FROM foods WHERE id = %s", (food_id,))
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()
