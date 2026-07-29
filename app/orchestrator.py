"""Lead research agent: plans the research, dispatches parallel reader
subagents, streams grounded progress via send_to_user, and submits a
validated itinerary through a strict tool schema.

Runs a manual agentic loop (create -> execute tool_use blocks concurrently ->
return all tool_results in ONE user message -> repeat). If ANTHROPIC_API_KEY
is unset, a scripted fallback exercises the same tools/statuses so the iOS
loading screen can be developed offline.
"""
import asyncio
import json
import logging
import os

from anthropic import APIStatusError, AsyncAnthropic
from pydantic import ValidationError
from . import appcache
from .corpus import CITY_FOODS, SPOTS, get_city_event_highlights, search_travel_blogs
from .models import Itinerary, ItineraryRequest, itinerary_tool_schema
from .progress import ProgressBus
from .subagents import read_articles_in_parallel

# ORCHESTRATOR_MODEL = os.environ.get("NEPTO_ORCHESTRATOR_MODEL", "claude-opus-4-8")
ORCHESTRATOR_MODEL = os.environ.get("NEPTO_ORCHESTRATOR_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free")
MAX_TURNS = max(1, int(os.environ.get("NEPTO_MAX_TURNS", "12")))
# Deliberately snug: every healthy turn observed is <=1600 output tokens, and
# thinking adds a few K more. The cap's real job is to make DEGENERATE turns
# (runaway strict-JSON, ~130 tok/s) fail in ~45s instead of ~2min, so the
# concise-retry recovery still fits inside the 180s request budget.
ORCHESTRATOR_MAX_TOKENS = max(1024, int(os.environ.get("NEPTO_ORCHESTRATOR_MAX_TOKENS", "6000")))
ORCHESTRATOR_EFFORT = os.environ.get("NEPTO_ORCHESTRATOR_EFFORT", "medium")
# Network-level timeout handled by the SDK (connect + between-chunk read on a
# streaming call). The overall wall-clock budget for a run lives in main.py
# (NEPTO_ITINERARY_TIMEOUT_SECONDS) — this one only catches a stalled stream.
ORCHESTRATOR_CALL_TIMEOUT_SECONDS = max(5, int(os.environ.get("NEPTO_ORCHESTRATOR_TIMEOUT_SECONDS", "90")))
# Passed to the SDK as max_retries: it retries only 408/409/429/5xx and
# connection errors, with backoff — 4xx schema errors are never retried.
ORCHESTRATOR_RETRIES = max(0, int(os.environ.get("NEPTO_ORCHESTRATOR_RETRIES", "2")))
TOOL_MAX_URLS = max(1, int(os.environ.get("NEPTO_TOOL_MAX_URLS", "24")))
# A submission the model can't fix in a few tries won't be fixed by burning
# the remaining turns either — abort with a clear error instead.
SUBMIT_MAX_FAILURES = max(1, int(os.environ.get("NEPTO_SUBMIT_MAX_FAILURES", "3")))

logger = logging.getLogger(__name__)

SYSTEM = """You are the lead trip-research agent for a Nepal itinerary planner.

Workflow (in order):
1. Call search_travel_blogs once per requested destination.
2. Call read_articles ONCE with every found URL, so all reader subagents run
   in parallel. Do not read articles one at a time.
3. Call send_to_user with exactly "Cross-referencing sources" while you
   compare the summaries, then exactly "Building recommendations" while you
   assemble the day-by-day plan.
4. Call submit_itinerary with the finished plan. Distances should come from the
   article summaries; if an article gives no distance, estimate conservatively
   and keep it plausible for the city.

Smart-itinerary requirements:
- If a spot article includes entry-fee data, populate entry_fee_foreign_npr and
  entry_fee_saarc_npr for that spot.
- Add 1-2 food_recommendations per day from the city's local cuisine when available.
- If events are available for the requested travel month, add them in event_highlights.
- Provide estimated_day_cost_npr and estimated_total_cost_npr when enough fee
  evidence exists.
- Keep the plan COMPACT: 3-5 spots per day, one short sentence per spot
  description (under 25 words), summary under 80 words. Submit the whole
  plan in a single submit_itinerary call.

Grounding rules — these are strict:
- Before reporting progress, audit each claim against a tool result from this
  session. Only report work you can point to evidence for.
- Never claim to be reading an article via send_to_user; "Reading ..."
  statuses are emitted automatically by the system when a fetch succeeds.
- Only include spots that appear in the article summaries you received.
- Match the plan exactly to the requested number of days, and respect the
  traveler's stated interests when choosing spots."""

TOOLS = [
    {
        "name": "search_travel_blogs",
        "description": "Search travel blogs covering one Nepal destination. Returns a list of {url, title, snippet}. Call once per destination.",
        "input_schema": {
            "type": "object",
            "properties": {"destination": {"type": "string", "description": "e.g. Kathmandu, Pokhara, Chitwan"}},
            "required": ["destination"],
        },
    },
    {
        "name": "read_articles",
        "description": "Dispatch one reader subagent per URL; all subagents scrape and summarize their article in parallel. Pass every URL you intend to read in a single call. Returns {url, title, summary} per article, or {url, error} for failed fetches.",
        "input_schema": {
            "type": "object",
            "properties": {
                "urls": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": TOOL_MAX_URLS}
            },
            "required": ["urls"],
        },
    },
    {
        "name": "send_to_user",
        "description": "Stream a short live status line to the user's loading screen, verbatim. Use for milestones like 'Cross-referencing sources' or 'Building recommendations'. Never for 'Reading ...' claims — those are emitted automatically on successful fetches.",
        "input_schema": {
            "type": "object",
            "properties": {"message": {"type": "string"}},
            "required": ["message"],
        },
    },
    {
        "name": "submit_itinerary",
        "description": (
            "Submit the final validated day-by-day itinerary. This ends the task. "
            "The days array must contain EXACTLY one entry per requested trip day "
            "(a 3-day trip = exactly 3 DayPlan entries), submitted in ONE call — "
            "never submit days individually. Keep descriptions to 1-2 sentences."
        ),
        "input_schema": itinerary_tool_schema(),
    },
]

SYSTEM_BLOCKS = [{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}]

_anthropic_client: AsyncAnthropic | None = None


def get_anthropic_client() -> AsyncAnthropic:
    global _anthropic_client
    if _anthropic_client is None:
        # Pull the OpenRouter key from your environment variables
        openrouter_key = os.environ.get("OPENROUTER_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")

        _anthropic_client = AsyncAnthropic(
            base_url="https://openrouter.ai/api",
            api_key=openrouter_key,
        )
    return _anthropic_client


async def close_anthropic_client() -> None:
    """Called from the app lifespan on shutdown."""
    global _anthropic_client
    if _anthropic_client is not None:
        await _anthropic_client.close()
        _anthropic_client = None


async def _handle_tool(
    block, client, bus: ProgressBus, state: dict, req: ItineraryRequest, request_id: str | None = None
) -> dict:
    """Execute one tool_use block; return its tool_result block."""
    result: dict = {"type": "tool_result", "tool_use_id": block.id}
    name, args = block.name, block.input
    logger.info("Tool start request_id=%s tool=%s", request_id, name)

    if name == "search_travel_blogs":
        hits = search_travel_blogs(args["destination"])
        await bus.send(f"Searching travel blogs for {args['destination']}")
        result["content"] = json.dumps(hits)

    elif name == "read_articles":
        urls = list(dict.fromkeys(args["urls"]))
        if len(urls) > TOOL_MAX_URLS:
            result["content"] = f"Rejected: read_articles accepts at most {TOOL_MAX_URLS} URLs per call."
            result["is_error"] = True
            return result
        reads = await read_articles_in_parallel(client, bus, urls, request_id=request_id)
        state["successful_reads"] += sum(1 for r in reads if "summary" in r)
        result["content"] = json.dumps(reads)

    elif name == "send_to_user":
        msg = args["message"].strip()
        if msg.lower().startswith("reading"):
            result["content"] = "Rejected: 'Reading ...' statuses are emitted automatically on successful fetches. Do not claim reads."
            result["is_error"] = True
        else:
            await bus.send(msg)
            result["content"] = "delivered"

    elif name == "submit_itinerary":
        if state["itinerary"] is not None:
            result["content"] = "Itinerary already accepted; the first submission was kept."
            return result
        if state["successful_reads"] == 0:
            result["content"] = "Rejected: no articles were successfully read yet. Research before submitting."
            result["is_error"] = True
            return result
        
        if not state.get("last_turn_thinking", False):
            logger.warning(
                "submit_itinerary called on a turn with thinking disabled request_id=%s — heuristic gap, tighten needs_thinking condition",
                request_id,
            )

        await bus.send("Validating itinerary")
        try:
            itinerary = Itinerary.model_validate(args)
            if len(itinerary.days) != req.days:
                raise ValueError(f"plan has {len(itinerary.days)} days, traveler asked for {req.days}")
        except (ValidationError, ValueError) as e:
            state["submit_failures"] = state.get("submit_failures", 0) + 1
            days_shape = [len(d.get("spots", [])) for d in args.get("days", []) if isinstance(d, dict)]
            logger.warning(
                "Itinerary validation failed request_id=%s attempt=%s days=%s spots_per_day=%s error=%s payload=%s",
                request_id,
                state["submit_failures"],
                len(args.get("days", [])),
                days_shape,
                str(e)[:400],
                json.dumps(args)[:1200],
            )
            result["content"] = (
                f"Validation failed: {e}. Resubmit the COMPLETE corrected plan in one "
                f"submit_itinerary call with exactly {req.days} days. Keep it concise: "
                "one short sentence per description — do not add new spots or detail."
            )
            result["is_error"] = True
            return result
        state["itinerary"] = itinerary
        result["content"] = "Itinerary accepted."

    else:
        result["content"] = f"Unknown tool {name}"
        result["is_error"] = True
    logger.info("Tool finish request_id=%s tool=%s is_error=%s", request_id, name, result.get("is_error", False))
    return result


async def _execute_tool_batch(
    tool_uses: list, client, bus: ProgressBus, state: dict, req: ItineraryRequest, request_id: str | None = None
) -> list[dict]:
    """Execute one turn's tool calls."""
    async def safe(block) -> dict:
        try:
            return await _handle_tool(block, client, bus, state, req, request_id=request_id)
        except Exception as e:
            logger.exception("Tool handler crashed request_id=%s tool=%s", request_id, block.name)
            return {
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": f"Tool {block.name} failed internally: {e}. Adjust and continue.",
                "is_error": True,
            }

    deferred = [b for b in tool_uses if b.name == "submit_itinerary"]
    immediate = [b for b in tool_uses if b.name != "submit_itinerary"]
    results = {r["tool_use_id"]: r for r in await asyncio.gather(*(safe(b) for b in immediate))}
    for block in deferred:
        results[block.id] = await safe(block)
    return [results[b.id] for b in tool_uses]

def _is_transient(e: APIStatusError) -> bool:
    """True for retryable failures: real 429/5xx, OR a provider-capacity
    error smuggled inside a 200 (OpenRouter streams some upstream failures
    as SSE error frames without setting a non-2xx HTTP status)."""
    if e.status_code == 429 or e.status_code >= 500:
        return True
    body = getattr(e, "body", None)
    if isinstance(body, dict):
        err = body.get("error", {})
        if isinstance(err, dict) and err.get("error_type") == "provider_unavailable":
            return True
    return "provider_unavailable" in str(e)


async def _orchestrator_turn(client: AsyncAnthropic, messages: list[dict], request_id: str | None, needs_thinking: bool):
    """One orchestrator turn with conditionally added adaptive thinking constraints."""
    turn_client = client.with_options(
        timeout=ORCHESTRATOR_CALL_TIMEOUT_SECONDS,
        max_retries=ORCHESTRATOR_RETRIES,
    )
 
    stream_kwargs = dict(
        model=ORCHESTRATOR_MODEL,
        max_tokens=ORCHESTRATOR_MAX_TOKENS,
        cache_control={"type": "ephemeral"},
        system=SYSTEM_BLOCKS,
        tools=TOOLS,
        messages=messages,
    )
 
    if needs_thinking:
        stream_kwargs["thinking"] = {"type": "adaptive"}
        stream_kwargs["output_config"] = {"effort": ORCHESTRATOR_EFFORT}
 
    RETRY_DELAYS = (2.0, 4.0)
    for attempt in range(len(RETRY_DELAYS) + 1):
        try:
            async with turn_client.messages.stream(**stream_kwargs) as stream:
                resp = await stream.get_final_message()
            break
        except APIStatusError as e:
            if attempt < len(RETRY_DELAYS) and _is_transient(e):
                logger.warning(
                    "Turn hit transient error (status=%s) request_id=%s; retrying in %.0fs (attempt %s/%s)",
                    e.status_code, request_id, RETRY_DELAYS[attempt], attempt + 1, len(RETRY_DELAYS),
                )
                await asyncio.sleep(RETRY_DELAYS[attempt])
                continue
            raise
    logger.info(
        "Orchestrator turn request_id=%s stop_reason=%s in=%s cached=%s out=%s thinking=%s",
        request_id,
        resp.stop_reason,
        resp.usage.input_tokens,
        resp.usage.cache_read_input_tokens,
        resp.usage.output_tokens,
        needs_thinking,
    )
    return resp
 


async def run_agent(req: ItineraryRequest, bus: ProgressBus, request_id: str | None = None) -> None:
    """Run the research agent."""
    try:
        logger.info(
            "Agent start request_id=%s destinations=%s days=%s",
            request_id,
            req.destinations,
            req.days,
        )
        if not os.environ.get("ANTHROPIC_API_KEY"):
            await _run_scripted(req, bus)
            logger.info("Agent scripted-mode completed request_id=%s", request_id)
            return

        client = get_anthropic_client()
        cache_key = appcache.itinerary_cache_key(req)
        cached_itinerary = await appcache.get_cached_itinerary(cache_key)
        if cached_itinerary is not None:
            await bus.send("Found a matching plan")
            await bus.itinerary(cached_itinerary)
            return
        
        state = {"successful_reads": 0, "itinerary": None, "overflow_retries": 0, "last_turn_thinking": False}
        task = (
            f"Plan a {req.days}-day Nepal trip covering: {', '.join(req.destinations)}. "
            f"Traveler interests: {', '.join(req.interests) or 'general sightseeing'}. "
            f"Travel month: {req.travel_month or 'unspecified'}. "
            f"Lodging preference: {req.lodging_preference or 'unspecified'}. "
            f"Your submit_itinerary call must contain exactly {req.days} entries in days "
            f"(day 1 through day {req.days}), all in a single call."
        )
        messages = [{"role": "user", "content": task}]

        for turn in range(MAX_TURNS):
            needs_thinking = state["successful_reads"] > 0
            state["last_turn_thinking"] = needs_thinking
            
            resp = await _orchestrator_turn(client, messages, request_id, needs_thinking)

            if resp.stop_reason == "refusal":
                await bus.error("The planner declined this request. Try different destinations or interests.")
                return
            if resp.stop_reason == "max_tokens":
                shape = [(b.type, len(getattr(b, "text", "") or "")) for b in resp.content]
                logger.warning(
                    "Turn overflowed max_tokens request_id=%s attempt=%s blocks=%s",
                    request_id, state["overflow_retries"] + 1, shape,
                )
                if state["overflow_retries"] == 0:
                    state["overflow_retries"] = 1
                    messages.append({
                        "role": "user",
                        "content": (
                            "Your previous response was cut off because it exceeded the length "
                            f"limit. Respond again, much more concisely: call submit_itinerary "
                            f"in a single call with exactly {req.days} days, at most 5 spots per "
                            "day, and one short sentence per description. No other text."
                        ),
                    })
                    continue
                await bus.error("The planner ran out of room composing the plan. Try fewer days or destinations.")
                return

            messages.append({"role": "assistant", "content": resp.content})
            for block in resp.content:
                if block.type == "text" and block.text.strip():
                    logger.info("Orchestrator says request_id=%s: %s", request_id, block.text.strip()[:300])
            tool_uses = [b for b in resp.content if b.type == "tool_use"]
            if not tool_uses:
                if resp.stop_reason == "pause_turn":
                    continue
                if resp.stop_reason == "end_turn" and state["itinerary"] is None and state.get("empty_turn_retries", 0) == 0:
                    state["empty_turn_retries"] = 1
                    logger.warning(
                        "Turn ended with no tool call and no itinerary request_id=%s; nudging model to submit",
                        request_id,
                    )
                    messages.append({
                        "role": "user",
                        "content": (
                            "You stopped without calling a tool. Call submit_itinerary now with "
                            f"the complete {req.days}-day plan based on the research you already "
                            "gathered. Do not explain — just call the tool."
                        ),
                    })
                    continue
                break
            
            results = await _execute_tool_batch(tool_uses, client, bus, state, req, request_id=request_id)
            content: list = list(results)
            if turn == MAX_TURNS - 2 and state["itinerary"] is None:
                content.append({
                    "type": "text",
                    "text": "This is your final turn: call submit_itinerary now with your best complete plan.",
                })
            messages.append({"role": "user", "content": content})
            if state["itinerary"] is not None:
                break
            if state.get("submit_failures", 0) >= SUBMIT_MAX_FAILURES:
                await bus.error("The planner couldn't assemble a valid itinerary for this request. Try adjusting days or destinations.")
                return

        if state["itinerary"] is None:
            await bus.error("The agent did not produce a valid itinerary.")
        else:
            payload = state["itinerary"].model_dump()
            await appcache.set_cached_itinerary(cache_key, payload)
            await bus.itinerary(payload)
            logger.info("Agent completed request_id=%s", request_id)

    except APIStatusError as e:
        logger.exception("Agent API error request_id=%s status=%s", request_id, e.status_code)
        if _is_transient(e):
            await bus.error("The AI service is briefly overloaded. Please try again in a moment.")
        else:
            await bus.error("Planning failed due to an invalid AI request. Please try again.")
    except Exception as e:
        logger.exception("Agent failed request_id=%s error=%s", request_id, e)
        await bus.error("Planning failed unexpectedly. Please try again.")


async def _run_scripted(req: ItineraryRequest, bus: ProgressBus) -> None:
    """No-LLM fallback: same tools, same verbatim statuses, canned plan."""
    for dest in req.destinations:
        hits = search_travel_blogs(dest)
        await bus.send(f"Searching travel blogs for {dest}")
        await read_articles_in_parallel(None, bus, [h["url"] for h in hits])

    for status in ("Cross-referencing sources", "Building recommendations", "Validating itinerary"):
        await bus.send(status)
        await asyncio.sleep(0.6)

    days, dests = [], [d for d in req.destinations if d.title() in SPOTS] or ["Kathmandu"]
    total_cost_npr = 0
    for i in range(req.days):
        dest = dests[min(i * len(dests) // req.days, len(dests) - 1)].title()
        pool = SPOTS[dest]
        picks = min(2, len(pool))
        spots = [pool[(i * 2 + j) % len(pool)] for j in range(picks)]
        day_cost = sum((s.get("entry_fee_foreign_npr") or 0) for s in spots)
        total_cost_npr += day_cost
        foods = [f.get("dish_name") for f in CITY_FOODS.get(dest, [])[:2] if f.get("dish_name")]
        events = get_city_event_highlights(dest, req.travel_month, limit=2)
        days.append({
            "day": i + 1,
            "location": dest,
            "spots": spots,
            "total_distance_km": round(sum(s["distance_from_previous_km"] for s in spots), 1),
            "food_recommendations": foods,
            "event_highlights": events,
            "estimated_day_cost_npr": day_cost if day_cost else None,
        })
    itinerary = Itinerary.model_validate({
        "summary": f"A {req.days}-day trip across {', '.join(dests)} (scripted mode — set ANTHROPIC_API_KEY for live research).",
        "days": days,
        "estimated_total_cost_npr": total_cost_npr if total_cost_npr else None,
    })
    await bus.itinerary(itinerary.model_dump())