"""Admin authentication: JWT tokens, password hashing, admin user management."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext

from neptou_api.config import PLACES_DB_PATH

SECRET_KEY = os.getenv("ADMIN_SECRET_KEY", "change-me-set-ADMIN_SECRET_KEY-in-env")
ALGORITHM = "HS256"
TOKEN_EXPIRE_MINUTES = 60 * 8  # 8 hours

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(PLACES_DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_admin_table() -> None:
    conn = _connect()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS admin_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                hashed_password TEXT NOT NULL,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        conn.commit()
    finally:
        conn.close()


def admin_count() -> int:
    conn = _connect()
    try:
        row = conn.execute("SELECT COUNT(*) FROM admin_users").fetchone()
        return row[0] if row else 0
    finally:
        conn.close()


def get_admin_user(username: str) -> Optional[sqlite3.Row]:
    conn = _connect()
    try:
        return conn.execute(
            "SELECT * FROM admin_users WHERE username = ?", (username,)
        ).fetchone()
    finally:
        conn.close()


def create_admin_user(username: str, password: str) -> bool:
    hashed = pwd_context.hash(password)
    conn = _connect()
    try:
        conn.execute(
            "INSERT INTO admin_users (username, hashed_password) VALUES (?, ?)",
            (username, hashed),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(username: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": username, "exp": expire}, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> Optional[str]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload.get("sub")
    except JWTError:
        return None
