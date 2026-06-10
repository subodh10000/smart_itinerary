"""Admin authentication: JWT tokens, password hashing, admin user management."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import psycopg2
import psycopg2.extras
from jose import JWTError, jwt
from passlib.context import CryptContext

from neptou_api.config import DATABASE_URL

# No fallback: validate_required_env() rejects startup when this is unset,
# so tokens can never be signed with a known default.
SECRET_KEY = os.getenv("ADMIN_SECRET_KEY", "")
ALGORITHM = "HS256"
TOKEN_EXPIRE_MINUTES = 60 * 8  # 8 hours

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _prep_password(password: str) -> bytes:
    # bcrypt hard-limits at 72 bytes; truncate to 70 for a safe margin
    return password.encode("utf-8")[:70]


def _connect() -> psycopg2.extensions.connection:
    return psycopg2.connect(DATABASE_URL)


def init_admin_table() -> None:
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS admin_users (
                    id SERIAL PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    hashed_password TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW()
                )
            """)
        conn.commit()
    finally:
        conn.close()


def admin_count() -> int:
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM admin_users")
            row = cur.fetchone()
            return row[0] if row else 0
    finally:
        conn.close()


def get_admin_user(username: str) -> Optional[dict]:
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT * FROM admin_users WHERE username = %s", (username,))
            return cur.fetchone()
    finally:
        conn.close()


def create_admin_user(username: str, password: str) -> bool:
    hashed = pwd_context.hash(_prep_password(password))
    conn = _connect()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO admin_users (username, hashed_password) VALUES (%s, %s)",
                (username, hashed),
            )
        conn.commit()
        return True
    except psycopg2.IntegrityError:
        conn.rollback()
        return False
    finally:
        conn.close()


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(_prep_password(plain), hashed)


def create_access_token(username: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": username, "exp": expire}, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> Optional[str]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload.get("sub")
    except JWTError:
        return None
