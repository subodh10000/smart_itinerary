"""Admin CRUD for places — requires Bearer token from admin login."""

from __future__ import annotations

import uuid
from typing import Literal, Optional

import psycopg2
import psycopg2.extras
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from neptou_api import auth
from neptou_api.config import DATABASE_URL

router = APIRouter(prefix="/admin/places", tags=["admin-places"])
bearer = HTTPBearer()


def _connect() -> psycopg2.extensions.connection:
    return psycopg2.connect(DATABASE_URL)


def require_admin(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    username = auth.decode_token(credentials.credentials)
    if not username:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return username


class PlaceIn(BaseModel):
    name: str
    name_nepali: Optional[str] = None
    description: Optional[str] = None
    category: Optional[Literal["temple", "culture", "nature", "food", "trek", "viewpoint", "unclassified"]] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    geohash: Optional[str] = None
    is_hidden_gem: bool = False
    tips: Optional[list[str]] = None
    rating: Optional[float] = None
    review_count: Optional[int] = None
    opening_hours: Optional[str] = None
    entry_fee: Optional[str] = None
    image_url: Optional[str] = None
    image_author: Optional[str] = None
    image_license: Optional[str] = None
    image_source_url: Optional[str] = None
    division_id: Optional[str] = None


@router.get("")
def list_places(
    admin: str = Depends(require_admin),
    name: Optional[str] = Query(default=None),
    country: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    municipality: Optional[str] = Query(default=None),
    limit: int = Query(default=100, le=500),
):
    conditions, params = [], []
    if name:
        conditions.append("p.name ILIKE %s")
        params.append(f"%{name}%")
    if country:
        conditions.append("d.country ILIKE %s")
        params.append(f"%{country}%")
    if state:
        conditions.append("d.state ILIKE %s")
        params.append(f"%{state}%")
    if district:
        conditions.append("d.district ILIKE %s")
        params.append(f"%{district}%")
    if municipality:
        conditions.append("d.municipality ILIKE %s")
        params.append(f"%{municipality}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    params.append(limit)

    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(f"""
                SELECT p.id, p.name, p.name_nepali, p.description, p.category,
                       p.latitude, p.longitude, p.geohash,
                       p.is_hidden_gem, p.tips, p.rating,
                       p.review_count, p.opening_hours, p.entry_fee,
                       p.image_url, p.image_author, p.image_license, p.image_source_url, p.division_id,
                       d.country, d.state, d.district, d.municipality
                FROM places p
                LEFT JOIN place_divisions d ON p.division_id = d.id
                {where}
                ORDER BY p.name
                LIMIT %s
            """, params)
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


@router.get("/{place_id}")
def get_place(place_id: str, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("""
                SELECT p.*, d.country, d.state, d.district, d.municipality
                FROM places p
                LEFT JOIN place_divisions d ON p.division_id = d.id
                WHERE p.id = %s
            """, (place_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Place not found")
            return dict(row)
    finally:
        conn.close()


@router.post("")
def create_place(place: PlaceIn, admin: str = Depends(require_admin)):
    new_id = str(uuid.uuid4())
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO places (id, name, name_nepali, description, category, latitude, longitude, geohash, "
                "is_hidden_gem, tips, rating, review_count, opening_hours, entry_fee, image_url, image_author, image_license, image_source_url, division_id) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (new_id, place.name, place.name_nepali, place.description, place.category,
                 place.latitude, place.longitude, place.geohash,
                 place.is_hidden_gem, place.tips,
                 place.rating, place.review_count, place.opening_hours, place.entry_fee,
                 place.image_url, place.image_author, place.image_license, place.image_source_url, place.division_id),
            )
        conn.commit()
        return {"id": new_id, **place.model_dump()}
    finally:
        conn.close()


@router.put("/{place_id}")
def update_place(place_id: str, place: PlaceIn, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM places WHERE id = %s", (place_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Place not found")
            cur.execute(
                # tips=COALESCE(%s, tips): a NULL/omitted tips leaves the stored
                # value untouched (defense-in-depth against clients that don't
                # send tips), while an explicit array — including [] to clear —
                # still overwrites.
                "UPDATE places SET name=%s, name_nepali=%s, description=%s, category=%s, "
                "latitude=%s, longitude=%s, geohash=%s, "
                "is_hidden_gem=%s, tips=COALESCE(%s, tips), rating=%s, review_count=%s, "
                "opening_hours=%s, entry_fee=%s, image_url=%s, image_author=%s, image_license=%s, image_source_url=%s, division_id=%s "
                "WHERE id=%s",
                (place.name, place.name_nepali, place.description, place.category,
                 place.latitude, place.longitude, place.geohash,
                 place.is_hidden_gem, place.tips,
                 place.rating, place.review_count, place.opening_hours, place.entry_fee,
                 place.image_url, place.image_author, place.image_license, place.image_source_url, place.division_id, place_id),
            )
        conn.commit()
        return {"id": place_id, **place.model_dump()}
    finally:
        conn.close()


@router.delete("/{place_id}")
def delete_place(place_id: str, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM places WHERE id = %s", (place_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Place not found")
            cur.execute("DELETE FROM places WHERE id = %s", (place_id,))
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()
