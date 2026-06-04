"""Admin CRUD for places — requires Bearer token from admin login."""

from __future__ import annotations

import uuid

import psycopg2
import psycopg2.extras
from fastapi import APIRouter, Depends, HTTPException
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
    description: str = ""
    latitude: float = 0.0
    longitude: float = 0.0
    geohash: str = ""


@router.get("")
def list_places(admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                "SELECT id, name, description, latitude, longitude, geohash FROM places ORDER BY name"
            )
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


@router.get("/{place_id}")
def get_place(place_id: str, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT * FROM places WHERE id = %s", (place_id,))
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
                "INSERT INTO places (id, name, description, latitude, longitude, geohash) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (new_id, place.name, place.description, place.latitude, place.longitude, place.geohash),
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
                "UPDATE places SET name=%s, description=%s, latitude=%s, longitude=%s, geohash=%s WHERE id=%s",
                (place.name, place.description, place.latitude, place.longitude, place.geohash, place_id),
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
