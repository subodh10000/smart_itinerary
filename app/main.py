import asyncio
import json
import logging
import os
import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

load_dotenv()

from contextlib import asynccontextmanager

from .corpus import SPOTS, close_http_client
from .models import ItineraryRequest
from .orchestrator import close_anthropic_client, run_agent
from .progress import ProgressBus


@asynccontextmanager
async def _lifespan(app: FastAPI):
    yield
    await close_anthropic_client()
    await close_http_client()


app = FastAPI(title="Nepto Itinerary Agent", version="0.1.0", lifespan=_lifespan)

# uvicorn only configures its own loggers; without a root handler every
# app-level log line (request ids, per-turn usage, retries) is silently lost.
logging.basicConfig(
    level=os.environ.get("NEPTO_LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)

MAX_CONCURRENT_ITINERARIES = max(1, int(os.environ.get("NEPTO_MAX_CONCURRENT_ITINERARIES", "4")))
ITINERARY_TIMEOUT_SECONDS = max(10, int(os.environ.get("NEPTO_ITINERARY_TIMEOUT_SECONDS", "180")))
SSE_KEEPALIVE_SECONDS = max(5, int(os.environ.get("NEPTO_SSE_KEEPALIVE_SECONDS", "20")))
_ITINERARY_SEMAPHORE = asyncio.Semaphore(MAX_CONCURRENT_ITINERARIES)


_WEB_DIST = Path(__file__).parent.parent / "web" / "dist"

# Friendlier alias wins when several names share one spot list (Everest vs
# Solukhumbu, etc.); everything else keeps its corpus name.
_PREFERRED_NAMES = ["Kathmandu", "Pokhara", "Chitwan", "Everest", "Annapurna", "Patan", "Lumbini", "Mustang"]
_HIDDEN = {"unknown", "nepal"}

# Per-destination display metadata (emoji + region label)
_DEST_META: dict[str, tuple[str, str]] = {
    # name: (emoji, region)
    "Kathmandu":      ("🏛️",  "Central Nepal"),
    "Patan":          ("🏛️",  "Central Nepal"),
    "Bhaktapur":      ("🏛️",  "Central Nepal"),
    "Nagarkot":       ("🌄",  "Central Nepal"),
    "Kavrepalanchok": ("🌄",  "Central Nepal"),
    "Nuwakot":        ("🏛️",  "Central Nepal"),
    "Sindhupalchok":  ("🏔️",  "Central Nepal"),
    "Makwanpur":      ("🌿",  "Central Nepal"),
    "Makawanpur":     ("🌿",  "Central Nepal"),
    "Pokhara":        ("🌊",  "Lakes & Mountains"),
    "Annapurna":      ("🏔️",  "Lakes & Mountains"),
    "Kaski":          ("🌊",  "Lakes & Mountains"),
    "Myagdi":         ("🏔️",  "Lakes & Mountains"),
    "Baglung":        ("🌿",  "Lakes & Mountains"),
    "Lamjung":        ("🏔️",  "Lakes & Mountains"),
    "Gorkha":         ("🏛️",  "Lakes & Mountains"),
    "Tanahun":        ("🌿",  "Lakes & Mountains"),
    "Syangja":        ("🌿",  "Lakes & Mountains"),
    "Manang":         ("🏔️",  "Himalayan Trek"),
    "Mustang":        ("🏜️",  "Himalayan Trek"),
    "Everest":        ("🏔️",  "Himalayan Trek"),
    "Solukhumbu":     ("🏔️",  "Himalayan Trek"),
    "Dolpa":          ("🏔️",  "Himalayan Trek"),
    "Mugu":           ("🏔️",  "Himalayan Trek"),
    "Dolakha":        ("🏔️",  "Himalayan Trek"),
    "Ramechhap":      ("🏔️",  "Himalayan Trek"),
    "Sankhuwasabha":  ("🏔️",  "Himalayan Trek"),
    "Chitwan":        ("🐘",  "Wildlife"),
    "Bardiya":        ("🐘",  "Wildlife"),
    "Parasi":         ("🌿",  "Wildlife"),
    "Banke":          ("🌿",  "Wildlife"),
    "Lumbini":        ("🕌",  "Cultural Sites"),
    "Palpa":          ("🏛️",  "Cultural Sites"),
    "Gulmi":          ("🌿",  "Cultural Sites"),
    "Arghakhanchi":   ("🏛️",  "Cultural Sites"),
    "Dang":           ("🌿",  "Western Nepal"),
    "Kailali":        ("🌿",  "Western Nepal"),
    "Dhangadhi":      ("🌿",  "Western Nepal"),
    "Tikapur":        ("🌿",  "Western Nepal"),
    "Ghodaghodi":     ("🌿",  "Western Nepal"),
    "Achham":         ("🏔️",  "Western Nepal"),
    "Bajhang":        ("🏔️",  "Western Nepal"),
    "Baitadi":        ("🏔️",  "Western Nepal"),
    "Darchula":       ("🏔️",  "Western Nepal"),
    "Kanchanpur":     ("🌿",  "Western Nepal"),
    "Surkhet":        ("🌄",  "Western Nepal"),
    "Ilam":           ("🍃",  "Eastern Nepal"),
    "Jhapa":          ("🍃",  "Eastern Nepal"),
    "Morang":         ("🏙️",  "Eastern Nepal"),
    "Sunsari":        ("🏙️",  "Eastern Nepal"),
    "Dhankuta":       ("🌄",  "Eastern Nepal"),
    "Khotang":        ("🌿",  "Eastern Nepal"),
    "Saptari":        ("🌿",  "Eastern Nepal"),
    "Siraha":         ("🌿",  "Eastern Nepal"),
    "Mahottari":      ("🌿",  "Eastern Nepal"),
    "Dhanusha":       ("🏛️",  "Eastern Nepal"),
    "Rautahat":       ("🌿",  "Eastern Nepal"),
    "Bara":           ("🌿",  "Eastern Nepal"),
    "Sindhuli":       ("🌿",  "Eastern Nepal"),
}


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/destinations")
async def list_destinations():
    """Full destination list with emoji and region, derived from the loaded corpus."""
    seen_lists: dict[int, dict] = {}
    for name in sorted(SPOTS, key=lambda n: (n not in _PREFERRED_NAMES, n)):
        spots = SPOTS[name]
        if not spots or name.lower() in _HIDDEN or id(spots) in seen_lists:
            continue
        emoji, region = _DEST_META.get(name, ("🇳🇵", "Nepal"))
        seen_lists[id(spots)] = {
            "name": name,
            "spots": len(spots),
            "emoji": emoji,
            "region": region,
        }
    dests = sorted(seen_lists.values(), key=lambda d: (-d["spots"], d["name"]))
    return {"destinations": dests}


@app.post("/api/itinerary")
async def plan_itinerary(req: ItineraryRequest):
    """Kick off the research agent; stream progress + final itinerary as SSE.

    Events: {"type": "status", "message": ...}   — live loading-screen lines
            {"type": "itinerary", "data": {...}} — final structured plan
            {"type": "error", "message": ...}
    """
    bus = ProgressBus()
    request_id = str(uuid.uuid4())
    logger.info(
        "Itinerary request accepted request_id=%s destinations=%s days=%s",
        request_id,
        req.destinations,
        req.days,
    )

    async def _run_guarded() -> None:
        # Sole owner of the bus lifecycle: run_agent never closes it, so the
        # specific messages below always win over the generic close fallback.
        try:
            # Acquire admission BEFORE starting the execution deadline —
            # time spent queued behind other runs must not eat the budget.
            async with _ITINERARY_SEMAPHORE:
                try:
                    await asyncio.wait_for(
                        run_agent(req, bus, request_id=request_id),
                        timeout=ITINERARY_TIMEOUT_SECONDS,
                    )
                except asyncio.TimeoutError:
                    logger.warning(
                        "Itinerary timed out request_id=%s timeout_s=%s", request_id, ITINERARY_TIMEOUT_SECONDS
                    )
                    await bus.error("Planning timed out. Please try again with fewer destinations.")
        except Exception:
            logger.exception("Itinerary crashed request_id=%s", request_id)
            await bus.error("Planner encountered an internal error.")
        finally:
            await bus.close()

    agent = asyncio.create_task(_run_guarded())

    async def stream():
        try:
            while True:
                try:
                    async with asyncio.timeout(SSE_KEEPALIVE_SECONDS):
                        event = await bus.next_event()
                except TimeoutError:
                    yield ": ping\n\n"  # keepalive comment frame
                    continue
                if event is None:  # bus closed
                    break
                yield f"data: {json.dumps(event)}\n\n"
        finally:
            # Runs on normal completion AND client disconnect (generator close).
            if not agent.done():
                agent.cancel()
                logger.info("Itinerary request cancelled by client request_id=%s", request_id)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "X-Request-ID": request_id,
        },
    )


# ── Serve the React SPA (only when the built dist exists) ───────────────────
if _WEB_DIST.exists():
    app.mount("/assets", StaticFiles(directory=_WEB_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        # Unknown API routes must 404 as JSON, not silently return the SPA.
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Unknown API endpoint")
        return FileResponse(_WEB_DIST / "index.html")
