"""Admin CRUD for places — requires Bearer token from admin login."""

from __future__ import annotations

import sqlite3
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from neptou_api import auth
from neptou_api.config import PLACES_DB_PATH

router = APIRouter(prefix="/admin/places", tags=["admin-places"])
bearer = HTTPBearer()


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(PLACES_DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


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
        rows = conn.execute(
            "SELECT id, name, description, latitude, longitude, geohash FROM places ORDER BY name"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@router.get("/{place_id}")
def get_place(place_id: str, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        row = conn.execute("SELECT * FROM places WHERE id = ?", (place_id,)).fetchone()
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
        conn.execute(
            "INSERT INTO places (id, name, description, latitude, longitude, geohash) VALUES (?,?,?,?,?,?)",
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
        if not conn.execute("SELECT id FROM places WHERE id = ?", (place_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Place not found")
        conn.execute(
            "UPDATE places SET name=?, description=?, latitude=?, longitude=?, geohash=? WHERE id=?",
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
        if not conn.execute("SELECT id FROM places WHERE id = ?", (place_id,)).fetchone():
            raise HTTPException(status_code=404, detail="Place not found")
        conn.execute("DELETE FROM places WHERE id = ?", (place_id,))
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()
