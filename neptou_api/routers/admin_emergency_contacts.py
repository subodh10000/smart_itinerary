"""Admin CRUD for emergency contacts — requires Bearer token from admin login."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Optional

import psycopg2
import psycopg2.extras
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from neptou_api import auth
from neptou_api.config import DATABASE_URL

router = APIRouter(prefix="/admin/emergency-contacts", tags=["admin-emergency-contacts"])
bearer = HTTPBearer()


def _connect() -> psycopg2.extensions.connection:
    return psycopg2.connect(DATABASE_URL)


def init_emergency_contacts_table() -> None:
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS emergency_contacts (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    category TEXT,
                    description TEXT,
                    available_24_7 BOOLEAN DEFAULT FALSE,
                    languages TEXT[] DEFAULT '{}',
                    additional_info TEXT,
                    last_verified DATE,
                    source_note TEXT,
                    created_at TIMESTAMP DEFAULT NOW()
                )
            """)
        conn.commit()
    finally:
        conn.close()


def require_admin(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    username = auth.decode_token(credentials.credentials)
    if not username:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return username


class EmergencyContactIn(BaseModel):
    name: str
    phone: str
    category: Optional[str] = None
    description: Optional[str] = None
    available_24_7: bool = False
    languages: Optional[list[str]] = None
    additional_info: Optional[str] = None
    last_verified: Optional[date] = None
    source_note: Optional[str] = None


@router.get("")
def list_contacts(
    admin: str = Depends(require_admin),
    name: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    limit: int = Query(default=200, le=500),
):
    conditions, params = [], []
    if name:
        conditions.append("name ILIKE %s")
        params.append(f"%{name}%")
    if category:
        conditions.append("category ILIKE %s")
        params.append(f"%{category}%")

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    params.append(limit)

    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                f"""
                SELECT id, name, phone, category, description, available_24_7,
                       languages, additional_info, last_verified, source_note
                FROM emergency_contacts
                {where}
                ORDER BY category NULLS LAST, name
                LIMIT %s
                """,
                params,
            )
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


@router.get("/{contact_id}")
def get_contact(contact_id: str, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT * FROM emergency_contacts WHERE id = %s", (contact_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Contact not found")
            return dict(row)
    finally:
        conn.close()


@router.post("")
def create_contact(contact: EmergencyContactIn, admin: str = Depends(require_admin)):
    new_id = str(uuid.uuid4())
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO emergency_contacts (id, name, phone, category, description, "
                "available_24_7, languages, additional_info, last_verified, source_note) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    new_id,
                    contact.name,
                    contact.phone,
                    contact.category,
                    contact.description,
                    contact.available_24_7,
                    contact.languages,
                    contact.additional_info,
                    contact.last_verified,
                    contact.source_note,
                ),
            )
        conn.commit()
        return {"id": new_id, **contact.model_dump(mode="json")}
    finally:
        conn.close()


@router.put("/{contact_id}")
def update_contact(contact_id: str, contact: EmergencyContactIn, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM emergency_contacts WHERE id = %s", (contact_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Contact not found")
            cur.execute(
                "UPDATE emergency_contacts SET name=%s, phone=%s, category=%s, description=%s, "
                "available_24_7=%s, languages=%s, additional_info=%s, last_verified=%s, source_note=%s "
                "WHERE id=%s",
                (
                    contact.name,
                    contact.phone,
                    contact.category,
                    contact.description,
                    contact.available_24_7,
                    contact.languages,
                    contact.additional_info,
                    contact.last_verified,
                    contact.source_note,
                    contact_id,
                ),
            )
        conn.commit()
        return {"id": contact_id, **contact.model_dump(mode="json")}
    finally:
        conn.close()


@router.delete("/{contact_id}")
def delete_contact(contact_id: str, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM emergency_contacts WHERE id = %s", (contact_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Contact not found")
            cur.execute("DELETE FROM emergency_contacts WHERE id = %s", (contact_id,))
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()
