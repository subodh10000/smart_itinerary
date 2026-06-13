import logging

from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from neptou_api.database import search_places_for_chat, search_foods_for_chat
from neptou_api.llm import generate_answer_anthropic
from neptou_api.ratelimit import limiter, LLM_RATE_LIMIT
from neptou_api.schemas import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
@limiter.limit(LLM_RATE_LIMIT)
async def chat(request: Request, req: ChatRequest) -> ChatResponse:
    max_turns = 20
    history = req.history[-max_turns:]

    db_places = None
    db_foods = None

    # Server-side RAG: when no explicit context is provided by the client,
    # search the DB with the latest user message and inject matching records.
    if not req.place_context and not req.food_context:
        last_user = next((m.content for m in reversed(history) if m.role == "user"), None)
        if last_user and len(last_user.strip()) > 2:
            db_places, db_foods = await run_in_threadpool(
                lambda q: (search_places_for_chat(q), search_foods_for_chat(q)),
                last_user,
            )

    try:
        response_text, followups = await generate_answer_anthropic(
            history=history,
            place=req.place_context,
            food=req.food_context,
            db_places=db_places,
            db_foods=db_foods,
        )
    except Exception:
        logger.exception("chat: LLM call failed")
        raise HTTPException(status_code=502, detail="AI service unavailable")

    return ChatResponse(response=response_text, follow_up_questions=followups)
