import logging

from fastapi import APIRouter, HTTPException, Request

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

    try:
        response_text, followups = await generate_answer_anthropic(
            history=history,
            place=req.place_context,
            food=req.food_context,
        )
    except Exception:
        logger.exception("chat: LLM call failed")
        raise HTTPException(status_code=502, detail="AI service unavailable")

    return ChatResponse(response=response_text, follow_up_questions=followups)
