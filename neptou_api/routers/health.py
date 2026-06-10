import logging

import psycopg2
from fastapi import APIRouter, Response

from neptou_api.config import DATABASE_URL

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health")
def health(response: Response) -> dict:
    """Liveness + database reachability.

    Returns 503 when Supabase is unreachable so Render (and the NeptouWeb
    warmup ping) see real status instead of an unconditional ok.
    """
    try:
        conn = psycopg2.connect(DATABASE_URL, connect_timeout=3)
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        finally:
            conn.close()
    except Exception:
        logger.exception("health: database unreachable")
        response.status_code = 503
        return {"status": "degraded", "database": "unreachable"}

    return {"status": "ok", "database": "ok"}
