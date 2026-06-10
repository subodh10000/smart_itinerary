import logging

from fastapi import APIRouter, HTTPException, Request

from neptou_api.llm import generate_optimized_itinerary_anthropic
from neptou_api.ratelimit import limiter, LLM_RATE_LIMIT
from neptou_api.schemas import OptimizeRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["optimize"])


@router.post("/optimize-itinerary")
@limiter.limit(LLM_RATE_LIMIT)
async def optimize_itinerary(request: Request, req: OptimizeRequest) -> dict:
    try:
        return await generate_optimized_itinerary_anthropic(req)
    except Exception:
        logger.exception("optimize: LLM call failed")
        raise HTTPException(status_code=502, detail="AI service unavailable")
