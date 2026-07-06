import asyncio
from types import SimpleNamespace

import app.orchestrator as orch
from app.models import ItineraryRequest
from app.progress import ProgressBus


def _text_block(text: str):
    return SimpleNamespace(type="text", text=text)

def _tool_block(tool_use_id: str, name: str, input_data: dict):
    return SimpleNamespace(type="tool_use", id=tool_use_id, name=name, input=input_data)

def _resp(stop_reason: str, content: list):
    return SimpleNamespace(stop_reason=stop_reason, content=content)


VALID_PLAN = {
    "summary": "One day in Pokhara",
    "days": [{
        "day": 1,
        "location": "Pokhara",
        "spots": [{"name": "Phewa Lake", "description": "Boat ride", "distance_from_previous_km": 0}],
        "total_distance_km": 0,
    }],
}


def _run(turns: list, req: ItineraryRequest, monkeypatch) -> tuple[list[dict], list[list[dict]]]:
    """Drive run_agent against a canned sequence of orchestrator turns."""
    seen_messages: list[list[dict]] = []
    turn_iter = iter(turns)

    async def fake_turn(client, messages, request_id):
        seen_messages.append([dict(m) for m in messages])
        return next(turn_iter)

    async def fake_reads(client, bus, urls, request_id=None):
        return [{"url": u, "title": "t", "summary": "s"} for u in urls]

    monkeypatch.setattr(orch, "_orchestrator_turn", fake_turn)
    monkeypatch.setattr(orch, "read_articles_in_parallel", fake_reads)
    monkeypatch.setattr(orch, "get_anthropic_client", lambda: object())
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    async def scenario():
        bus = ProgressBus()
        await orch.run_agent(req, bus, request_id="r")
        await bus.close()
        return [e async for e in bus.events()]

    return asyncio.run(scenario()), seen_messages


def test_max_tokens_turn_is_retried_once_with_concise_instruction(monkeypatch) -> None:
    req = ItineraryRequest(destinations=["Pokhara"], days=1)
    turns = [
        _resp("tool_use", [_tool_block("t1", "read_articles", {"urls": ["data://x/1"]})]),
        _resp("max_tokens", [_text_block("giant runaway json...")]),          # overflow — discarded
        _resp("tool_use", [_tool_block("t2", "submit_itinerary", VALID_PLAN)]),  # concise retry lands
    ]
    events, seen = _run(turns, req, monkeypatch)

    assert events[-1]["type"] == "itinerary"
    # The truncated assistant turn must NOT appear in the retry's history,
    # and the corrective instruction must.
    retry_history = seen[2]
    assert all("runaway" not in str(m.get("content")) for m in retry_history)
    assert any("cut off" in str(m.get("content")) for m in retry_history)


def test_second_overflow_aborts_with_specific_error(monkeypatch) -> None:
    req = ItineraryRequest(destinations=["Pokhara"], days=1)
    turns = [
        _resp("max_tokens", [_text_block("overflow 1")]),
        _resp("max_tokens", [_text_block("overflow 2")]),
    ]
    events, _ = _run(turns, req, monkeypatch)

    errors = [e for e in events if e["type"] == "error"]
    assert len(errors) == 1
    assert "ran out of room" in errors[0]["message"]
