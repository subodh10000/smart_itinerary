import asyncio

import app.orchestrator as orch
from app.models import ItineraryRequest
from app.orchestrator import _execute_tool_batch, close_anthropic_client, get_anthropic_client
from app.progress import ProgressBus


class DummyBlock:
    def __init__(self, tool_use_id: str, name: str, input_data: dict):
        self.id = tool_use_id
        self.name = name
        self.input = input_data


VALID_ITINERARY = {
    "summary": "One day in Kathmandu",
    "days": [
        {
            "day": 1,
            "location": "Kathmandu",
            "spots": [{"name": "Boudhanath", "description": "Great stupa", "distance_from_previous_km": 0}],
            "total_distance_km": 0,
        }
    ],
}


def test_same_turn_read_and_submit_do_not_race(monkeypatch) -> None:
    """Regression: submit_itinerary emitted in the SAME turn as read_articles
    must see the read results (old code gathered them blindly, so submit was
    spuriously rejected with 'no articles read')."""

    async def slow_reads(client, bus, urls, request_id=None):
        await asyncio.sleep(0.2)
        return [{"url": u, "title": "t", "summary": "s"} for u in urls]

    monkeypatch.setattr(orch, "read_articles_in_parallel", slow_reads)

    async def scenario():
        state = {"successful_reads": 0, "itinerary": None}
        req = ItineraryRequest(destinations=["Kathmandu"], days=1)
        blocks = [
            DummyBlock("t1", "read_articles", {"urls": ["data://x/1"]}),
            DummyBlock("t2", "submit_itinerary", VALID_ITINERARY),
        ]
        results = await _execute_tool_batch(blocks, None, ProgressBus(), state, req, request_id="r")
        return state, results

    state, results = asyncio.run(scenario())
    by_id = {r["tool_use_id"]: r for r in results}
    assert not by_id["t2"].get("is_error"), by_id["t2"]["content"]
    assert state["itinerary"] is not None
    # Order of results matches the order of tool_use blocks.
    assert [r["tool_use_id"] for r in results] == ["t1", "t2"]


def test_crashing_handler_becomes_is_error_result(monkeypatch) -> None:
    async def exploding_reads(client, bus, urls, request_id=None):
        raise RuntimeError("kaboom")

    monkeypatch.setattr(orch, "read_articles_in_parallel", exploding_reads)

    async def scenario():
        state = {"successful_reads": 0, "itinerary": None}
        req = ItineraryRequest(destinations=["Kathmandu"], days=1)
        blocks = [
            DummyBlock("t1", "read_articles", {"urls": ["data://x/1"]}),
            DummyBlock("t2", "send_to_user", {"message": "Cross-referencing sources"}),
        ]
        return await _execute_tool_batch(blocks, None, ProgressBus(), state, req, request_id="r")

    results = asyncio.run(scenario())
    by_id = {r["tool_use_id"]: r for r in results}
    assert by_id["t1"]["is_error"] is True and "kaboom" in by_id["t1"]["content"]
    assert by_id["t2"]["content"] == "delivered"  # sibling survived
    assert len(results) == 2  # every tool_use got a tool_result


def test_duplicate_submit_keeps_first_plan(monkeypatch) -> None:
    async def instant_reads(client, bus, urls, request_id=None):
        return [{"url": u, "title": "t", "summary": "s"} for u in urls]

    monkeypatch.setattr(orch, "read_articles_in_parallel", instant_reads)

    async def scenario():
        state = {"successful_reads": 0, "itinerary": None}
        req = ItineraryRequest(destinations=["Kathmandu"], days=1)
        second = dict(VALID_ITINERARY, summary="A different plan")
        blocks = [
            DummyBlock("t0", "read_articles", {"urls": ["data://x/1"]}),
            DummyBlock("t1", "submit_itinerary", VALID_ITINERARY),
            DummyBlock("t2", "submit_itinerary", second),
        ]
        results = await _execute_tool_batch(blocks, None, ProgressBus(), state, req, request_id="r")
        return state, {r["tool_use_id"]: r for r in results}

    state, by_id = asyncio.run(scenario())
    assert state["itinerary"].summary == "One day in Kathmandu"  # first wins
    assert not by_id["t2"].get("is_error")
    assert "already accepted" in by_id["t2"]["content"]


def test_shared_client_is_reused_and_closable(monkeypatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-used")

    async def scenario():
        first = get_anthropic_client()
        second = get_anthropic_client()
        assert first is second
        await close_anthropic_client()
        third = get_anthropic_client()
        assert third is not first
        await close_anthropic_client()

    asyncio.run(scenario())
