"""Environment-backed settings."""

from __future__ import annotations

import os

from dotenv import load_dotenv

# Load .env before any module reads os.environ at import time.
load_dotenv()

DATABASE_URL: str = os.environ.get("DATABASE_URL", "")
OPENAI_API_KEY: str = os.environ.get("OPENAI_API_KEY", "")
SUPABASE_URL: str = os.environ.get("SUPABASE_URL", "")
SUPABASE_KEY: str = os.environ.get("SUPABASE_KEY", "")
ANTHROPIC_API_KEY: str = os.environ.get("ANTHROPIC_API_KEY", "")  

# Static token that iOS clients must send as X-App-Token.
# Set APP_TOKEN in .env / Render dashboard to enable the check.
# If unset, the check is skipped (useful during local dev).
APP_TOKEN: str = os.environ.get("APP_TOKEN", "")

REQUIRED_ENV_VARS = ("DATABASE_URL","ADMIN_SECRET_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "SUPABASE_URL", "SUPABASE_KEY")


def validate_required_env() -> None:
    """Fail fast at startup instead of erroring on the first request."""
    missing = [key for key in REQUIRED_ENV_VARS if not os.environ.get(key)]
    if missing:
        raise RuntimeError(
            f"Missing required environment variables: {', '.join(missing)}. "
            "Set them in .env (local) or the Render dashboard (production)."
        )
