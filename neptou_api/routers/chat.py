import logging
from typing import Optional

from fastapi import APIRouter, Header, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from neptou_api import config
from neptou_api.database import (
    search_places_for_chat,
    search_foods_for_chat,
    search_emergency_contacts_for_chat,
)
from neptou_api.llm import generate_answer_anthropic
from neptou_api.ratelimit import limiter, LLM_RATE_LIMIT
from neptou_api.schemas import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)

MAX_MESSAGE_LENGTH = 2000

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
@limiter.limit(LLM_RATE_LIMIT)
async def chat(
    request: Request,
    req: ChatRequest,
    x_app_token: Optional[str] = Header(default=None),
) -> ChatResponse:
    if config.APP_TOKEN and x_app_token != config.APP_TOKEN:
        raise HTTPException(status_code=401, detail="Unauthorized")

    max_turns = 20
    history = req.history[-max_turns:]

    if any(len(m.content) > MAX_MESSAGE_LENGTH for m in history):
        raise HTTPException(status_code=400, detail="Message too long")

    db_places = None
    db_foods = None
    db_emergency_contacts = None

    # Server-side RAG: when no explicit context is provided by the client,
    # search the DB with the latest user message and inject matching records.
    if not req.place_context and not req.food_context:
        last_user = next((m.content for m in reversed(history) if m.role == "user"), None)
        if last_user and len(last_user.strip()) > 2:
            db_places, db_foods, db_emergency_contacts = await run_in_threadpool(
                lambda q: (
                    search_places_for_chat(q),
                    search_foods_for_chat(q),
                    search_emergency_contacts_for_chat(q),
                ),
                last_user,
            )

    try:
        response_text, followups = await generate_answer_anthropic(
            history=history,
            place=req.place_context,
            food=req.food_context,
            db_places=db_places,
            db_foods=db_foods,
            db_emergency_contacts=db_emergency_contacts,
        )
    except Exception:
        logger.exception("chat: LLM call failed")
        raise HTTPException(status_code=502, detail="AI service unavailable")

    return ChatResponse(response=response_text, follow_up_questions=followups)
