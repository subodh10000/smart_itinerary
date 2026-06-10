"""Environment-backed settings."""

from __future__ import annotations

import os

from dotenv import load_dotenv

# Load .env before any module reads os.environ at import time.
load_dotenv()

DATABASE_URL: str = os.environ.get("DATABASE_URL", "")

REQUIRED_ENV_VARS = ("DATABASE_URL", "ANTHROPIC_API_KEY", "ADMIN_SECRET_KEY")


def validate_required_env() -> None:
    """Fail fast at startup instead of erroring on the first request."""
    missing = [key for key in REQUIRED_ENV_VARS if not os.environ.get(key)]
    if missing:
        raise RuntimeError(
            f"Missing required environment variables: {', '.join(missing)}. "
            "Set them in .env (local) or the Render dashboard (production)."
        )
