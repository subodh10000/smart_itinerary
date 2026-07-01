"""Shared per-client-IP rate limiter for expensive (LLM) endpoints.

Requires uvicorn to run with --proxy-headers on Render so the client IP
comes from X-Forwarded-For instead of Render's proxy address.
"""

from __future__ import annotations

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

LLM_RATE_LIMIT = "10/minute"

# Throttle admin login to blunt brute-force / credential-stuffing per IP.
ADMIN_LOGIN_RATE_LIMIT = "5/minute"
