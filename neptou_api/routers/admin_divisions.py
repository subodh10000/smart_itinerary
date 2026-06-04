"""Admin CRUD for place divisions — requires Bearer token from admin login."""

from __future__ import annotations

import uuid
from typing import Optional

import psycopg2
import psycopg2.extras
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from neptou_api import auth
from neptou_api.config import DATABASE_URL

router = APIRouter(prefix="/admin/divisions", tags=["admin-divisions"])
bearer = HTTPBearer()


def _connect() -> psycopg2.extensions.connection:
    return psycopg2.connect(DATABASE_URL)


def require_admin(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    username = auth.decode_token(credentials.credentials)
    if not username:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return username


class DivisionIn(BaseModel):
    country: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    municipality: Optional[str] = None


@router.get("")
def list_divisions(admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                "SELECT id, country, state, district, municipality FROM place_divisions "
                "ORDER BY country, state, district, municipality"
            )
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


@router.get("/{division_id}")
def get_division(division_id: str, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT * FROM place_divisions WHERE id = %s", (division_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Division not found")
            return dict(row)
    finally:
        conn.close()


@router.post("")
def create_division(division: DivisionIn, admin: str = Depends(require_admin)):
    new_id = str(uuid.uuid4())
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO place_divisions (id, country, state, district, municipality) "
                "VALUES (%s, %s, %s, %s, %s)",
                (new_id, division.country, division.state, division.district, division.municipality),
            )
        conn.commit()
        return {"id": new_id, **division.model_dump()}
    finally:
        conn.close()


@router.put("/{division_id}")
def update_division(division_id: str, division: DivisionIn, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM place_divisions WHERE id = %s", (division_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Division not found")
            cur.execute(
                "UPDATE place_divisions SET country=%s, state=%s, district=%s, municipality=%s WHERE id=%s",
                (division.country, division.state, division.district, division.municipality, division_id),
            )
        conn.commit()
        return {"id": division_id, **division.model_dump()}
    finally:
        conn.close()


@router.delete("/{division_id}")
def delete_division(division_id: str, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM place_divisions WHERE id = %s", (division_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Division not found")
            cur.execute("DELETE FROM place_divisions WHERE id = %s", (division_id,))
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()
