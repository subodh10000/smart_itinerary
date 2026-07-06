import asyncio

import app.progress as progress_module
from app.progress import ProgressBus


async def _drain(bus: ProgressBus) -> list[dict]:
    return [event async for event in bus.events()]


def test_terminal_events_are_idempotent_first_wins() -> None:
    async def scenario():
        bus = ProgressBus()
        await bus.error("specific timeout message")
        await bus.error("later generic message")      # ignored
        await bus.itinerary({"days": []})             # ignored
        await bus.close()
        return await _drain(bus)

    events = asyncio.run(scenario())
    terminals = [e for e in events if e["type"] in ("error", "itinerary")]
    assert terminals == [{"type": "error", "message": "specific timeout message"}]


def test_sends_after_close_are_noops_and_close_is_idempotent() -> None:
    async def scenario():
        bus = ProgressBus()
        await bus.itinerary({"days": ["x"]})
        await bus.close()
        await bus.send("late status")   # no-op
        await bus.error("late error")   # no-op
        await bus.close()               # no second sentinel / no hang
        return await _drain(bus)

    events = asyncio.run(scenario())
    assert events == [{"type": "itinerary", "data": {"days": ["x"]}}]


def test_close_without_terminal_emits_generic_error() -> None:
    async def scenario():
        bus = ProgressBus()
        await bus.send("working...")
        await bus.close()
        return await _drain(bus)

    events = asyncio.run(scenario())
    assert events[-1]["type"] == "error"
    assert "unexpectedly" in events[-1]["message"]


def test_full_queue_never_blocks_and_terminal_survives(monkeypatch) -> None:
    monkeypatch.setattr(progress_module, "PROGRESS_QUEUE_MAXSIZE", 16)

    async def scenario():
        bus = ProgressBus()
        # Nobody consuming: overfill well past maxsize. Must not block.
        for i in range(50):
            await asyncio.wait_for(bus.send(f"status {i}"), timeout=1)
        await asyncio.wait_for(bus.error("the real error"), timeout=1)
        await asyncio.wait_for(bus.close(), timeout=1)
        return await _drain(bus)

    events = asyncio.run(scenario())
    assert len(events) <= 16
    assert events[-1] == {"type": "error", "message": "the real error"}
    # Oldest statuses were dropped, newest kept.
    assert events[0]["message"] != "status 0"
