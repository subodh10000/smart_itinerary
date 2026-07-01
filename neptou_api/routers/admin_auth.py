"""Admin auth endpoints: login, logout, register."""

from __future__ import annotations

import os

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from neptou_api import auth
from neptou_api.ratelimit import limiter, ADMIN_LOGIN_RATE_LIMIT

router = APIRouter(prefix="/admin", tags=["admin-auth"])

# Registration is gated on ADMIN_SETUP_SECRET being configured. If the env var
# is unset, registration is DISABLED entirely (403) — no open first-run window.
SETUP_SECRET = os.getenv("ADMIN_SETUP_SECRET", "")


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    password: str
    setup_secret: str = ""


@router.post("/login")
@limiter.limit(ADMIN_LOGIN_RATE_LIMIT)
def admin_login(request: Request, req: LoginRequest):
    user = auth.get_admin_user(req.username)
    if not user or not auth.verify_password(req.password, user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = auth.create_access_token(req.username)
    return {"token": token}


@router.post("/logout")
def admin_logout():
    return {"ok": True}


@router.post("/register")
def admin_register(req: RegisterRequest):
    # Registration requires ADMIN_SETUP_SECRET to be configured. With it unset,
    # there is no open registration window at all (previously the first admin
    # could be created by anyone before any admin existed).
    if not SETUP_SECRET:
        raise HTTPException(
            status_code=403,
            detail="Registration is disabled. Set ADMIN_SETUP_SECRET to enable it.",
        )
    if req.setup_secret != SETUP_SECRET:
        raise HTTPException(status_code=403, detail="Invalid setup secret")

    if len(req.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")

    ok = auth.create_admin_user(req.username, req.password)
    if not ok:
        raise HTTPException(status_code=409, detail="Username already taken")

    return {"ok": True}


@router.get("/status")
def admin_status():
    """Returns whether any admin accounts exist (used by setup page)."""
    return {"has_admins": auth.admin_count() > 0}
