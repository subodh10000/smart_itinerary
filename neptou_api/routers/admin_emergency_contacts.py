"""Admin CRUD for emergency contacts — requires Bearer token from admin login.

Operates on the canonical `emergency_contacts_rag` table — the same table the
chatbot's semantic search reads — so admin edits reach the bot. On create/update
the row's embedding is regenerated from its text (embed-on-write). Until an
OpenAI key is configured the row is written with a NULL embedding and stays
reachable via keyword search; it is upgraded to semantic once backfilled.

The API request/response field names are kept stable (`name`, `description`, …)
so the web admin and iOS clients need no changes. Internally `name` maps to the
`organization` column and `description` maps to `rag_chunk`.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

import psycopg2
import psycopg2.extras
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from neptou_api import auth
from neptou_api.config import DATABASE_URL
from neptou_api.database import embed_for_storage

router = APIRouter(prefix="/admin/emergency-contacts", tags=["admin-emergency-contacts"])
bearer = HTTPBearer()


def _connect() -> psycopg2.extensions.connection:
    return psycopg2.connect(DATABASE_URL)


def init_emergency_contacts_table() -> None:
    """Ensure the canonical RAG table has the admin-editable columns.

    The table and its pgvector `embedding` column are created out of band (via
    the data migration); here we only add the editorial columns the admin panel
    needs if they are missing. Idempotent, and tolerant of the table being
    absent (e.g. a local DB without the migration) so startup never fails.
    """
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                ALTER TABLE emergency_contacts_rag
                    ADD COLUMN IF NOT EXISTS available_24_7 BOOLEAN DEFAULT FALSE,
                    ADD COLUMN IF NOT EXISTS languages TEXT[] DEFAULT '{}',
                    ADD COLUMN IF NOT EXISTS additional_info TEXT,
                    ADD COLUMN IF NOT EXISTS last_verified DATE,
                    ADD COLUMN IF NOT EXISTS source_note TEXT
                """
            )
        conn.commit()
    except Exception as e:  # table missing locally, etc. — don't block startup
        conn.rollback()
        print(f"init_emergency_contacts_table: skipped ({e})")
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
    province: Optional[str] = None
    description: Optional[str] = None
    available_24_7: bool = False
    languages: Optional[list[str]] = None
    additional_info: Optional[str] = None
    last_verified: Optional[date] = None
    source_note: Optional[str] = None


# API field names ← RAG columns. `name`←organization, `description`←rag_chunk;
# the rest map 1:1. RAG-only columns (geo, sub_category, verified, …) are left
# untouched by the admin API.
_SELECT_COLUMNS = (
    "id, organization AS name, phone, category, province, rag_chunk AS description, "
    "available_24_7, languages, additional_info, last_verified, source_note"
)


def _embed_input(contact: EmergencyContactIn) -> str:
    """Text the row's embedding is built from — mirrors what chat searches on."""
    parts = [contact.name, contact.category, contact.description, contact.additional_info]
    return ". ".join(p for p in parts if p)


@router.get("")
def list_contacts(
    admin: str = Depends(require_admin),
    name: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    province: Optional[str] = Query(default=None),
    limit: int = Query(default=200, le=500),
):
    conditions, params = [], []
    if name:
        conditions.append("organization ILIKE %s")
        params.append(f"%{name}%")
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
                SELECT {_SELECT_COLUMNS}
                FROM emergency_contacts_rag
                {where}
                ORDER BY category NULLS LAST, organization
                LIMIT %s
                """,
                params,
            )
            return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


@router.get("/filters")
def filter_options(admin: str = Depends(require_admin)):
    """Distinct categories and provinces for the admin filter dropdowns.

    Declared BEFORE /{contact_id} so the literal path wins the route match in
    FastAPI (otherwise "filters" would be captured as a contact_id).
    """
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT DISTINCT category FROM emergency_contacts_rag "
                "WHERE category IS NOT NULL AND category <> '' ORDER BY category"
            )
            categories = [r[0] for r in cur.fetchall()]
            cur.execute(
                "SELECT DISTINCT province FROM emergency_contacts_rag "
                "WHERE province IS NOT NULL AND province <> '' ORDER BY province"
            )
            provinces = [r[0] for r in cur.fetchall()]
        return {"categories": categories, "provinces": provinces}
    finally:
        conn.close()


@router.get("/{contact_id}")
def get_contact(contact_id: int, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                f"SELECT {_SELECT_COLUMNS} FROM emergency_contacts_rag WHERE id = %s",
                (contact_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Contact not found")
            return dict(row)
    finally:
        conn.close()


@router.post("")
def create_contact(contact: EmergencyContactIn, admin: str = Depends(require_admin)):
    # RAG embed-on-write — DISABLED until OPENAI_API_KEY is available:
    # embedding = embed_for_storage(_embed_input(contact))
    embedding = None
    conn = _connect()
    try:
        with conn.cursor() as cur:
            # The RAG table's `id` has no sequence/IDENTITY we can rely on from
            # here, so we compute MAX(id)+1. Lock the table for the duration of
            # this transaction so two concurrent creates can't pick the same id.
            cur.execute("LOCK TABLE emergency_contacts_rag IN EXCLUSIVE MODE")
            cur.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM emergency_contacts_rag")
            new_id = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO emergency_contacts_rag
                    (id, organization, phone, category, province, rag_chunk, available_24_7,
                     languages, additional_info, last_verified, source_note, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector)
                """,
                (
                    new_id,
                    contact.name,
                    contact.phone,
                    contact.category,
                    contact.province,
                    contact.description,
                    contact.available_24_7,
                    contact.languages,
                    contact.additional_info,
                    contact.last_verified,
                    contact.source_note,
                    embedding,
                ),
            )
        conn.commit()
        return {"id": new_id, **contact.model_dump(mode="json")}
    finally:
        conn.close()


@router.put("/{contact_id}")
def update_contact(
    contact_id: int, contact: EmergencyContactIn, admin: str = Depends(require_admin)
):
    # RAG embed-on-write — DISABLED until OPENAI_API_KEY is available:
    # embedding = embed_for_storage(_embed_input(contact))
    embedding = None
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM emergency_contacts_rag WHERE id = %s", (contact_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Contact not found")

            set_clauses = [
                "organization=%s", "phone=%s", "category=%s", "province=%s", "rag_chunk=%s",
                "available_24_7=%s", "languages=%s", "additional_info=%s",
                "last_verified=%s", "source_note=%s",
            ]
            params = [
                contact.name, contact.phone, contact.category, contact.province, contact.description,
                contact.available_24_7, contact.languages, contact.additional_info,
                contact.last_verified, contact.source_note,
            ]
            # Only overwrite the embedding when we actually computed one, so an
            # edit made before the key exists doesn't wipe an imported vector.
            if embedding is not None:
                set_clauses.append("embedding=%s::vector")
                params.append(embedding)
            params.append(contact_id)

            cur.execute(
                f"UPDATE emergency_contacts_rag SET {', '.join(set_clauses)} WHERE id=%s",
                params,
            )
        conn.commit()
        return {"id": contact_id, **contact.model_dump(mode="json")}
    finally:
        conn.close()


@router.delete("/{contact_id}")
def delete_contact(contact_id: int, admin: str = Depends(require_admin)):
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM emergency_contacts_rag WHERE id = %s", (contact_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Contact not found")
            cur.execute("DELETE FROM emergency_contacts_rag WHERE id = %s", (contact_id,))
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()
