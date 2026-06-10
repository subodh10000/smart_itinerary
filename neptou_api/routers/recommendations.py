import logging
from typing import List

from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from neptou_api.database import fetch_all_place_names
from neptou_api.llm import generate_recommendations_anthropic
from neptou_api.ratelimit import limiter, LLM_RATE_LIMIT
from neptou_api.schemas import PlaceRecommendation, RecommendationRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["recommendations"])


@router.post("/recommendations", response_model=List[PlaceRecommendation])
@limiter.limit(LLM_RATE_LIMIT)
async def recommendations(request: Request, req: RecommendationRequest) -> List[PlaceRecommendation]:
    # psycopg2 is blocking — keep it off the event loop.
    place_names = await run_in_threadpool(fetch_all_place_names)
    if not place_names:
        return []
    try:
        return await generate_recommendations_anthropic(req, place_names)
    except Exception:
        logger.exception("recommendations: LLM call failed")
        raise HTTPException(status_code=502, detail="AI service unavailable")
