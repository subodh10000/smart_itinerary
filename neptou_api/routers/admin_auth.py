"""Admin auth endpoints: login, logout, register."""

from __future__ import annotations

import os

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from neptou_api import auth

router = APIRouter(prefix="/admin", tags=["admin-auth"])

# If ADMIN_SETUP_SECRET is set, registration always requires it.
# If not set, registration is only allowed when no admins exist (first-run only).
SETUP_SECRET = os.getenv("ADMIN_SETUP_SECRET", "")


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    password: str
    setup_secret: str = ""


@router.post("/login")
def admin_login(req: LoginRequest):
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
    if SETUP_SECRET:
        if req.setup_secret != SETUP_SECRET:
            raise HTTPException(status_code=403, detail="Invalid setup secret")
    else:
        if auth.admin_count() > 0:
            raise HTTPException(
                status_code=403,
                detail="Admin already exists. Set ADMIN_SETUP_SECRET to allow additional registrations.",
            )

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
