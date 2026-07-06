import asyncio

from fastapi.testclient import TestClient

import app.main as main_module


def test_itinerary_timeout_emits_error(monkeypatch) -> None:
    async def slow_agent(req, bus, request_id=None):
        await asyncio.sleep(2)

    monkeypatch.setattr(main_module, "ITINERARY_TIMEOUT_SECONDS", 1)
    monkeypatch.setattr(main_module, "run_agent", slow_agent)

    client = TestClient(main_module.app)
    response = client.post(
        "/api/itinerary",
        json={"destinations": ["Kathmandu"], "days": 3, "interests": []},
    )

    assert response.status_code == 200
    assert '"type": "error"' in response.text
    assert "timed out" in response.text


def test_timeout_message_not_shadowed_by_generic_close(monkeypatch) -> None:
    """Regression: an agent that streams statuses then stalls must surface the
    specific 'timed out' error, not the generic close-time fallback, and must
    deliver exactly one terminal event."""

    async def chatty_stalling_agent(req, bus, request_id=None):
        for i in range(5):
            await bus.send(f"working step {i}")
        await asyncio.sleep(5)  # exceeds the patched timeout

    monkeypatch.setattr(main_module, "ITINERARY_TIMEOUT_SECONDS", 1)
    monkeypatch.setattr(main_module, "run_agent", chatty_stalling_agent)

    client = TestClient(main_module.app)
    response = client.post(
        "/api/itinerary",
        json={"destinations": ["Pokhara"], "days": 2, "interests": []},
    )

    assert response.status_code == 200
    assert "timed out" in response.text
    assert "unexpectedly" not in response.text
    assert response.text.count('"type": "error"') == 1


def test_agent_crash_surfaces_specific_message(monkeypatch) -> None:
    async def crashing_agent(req, bus, request_id=None):
        raise RuntimeError("boom")

    monkeypatch.setattr(main_module, "run_agent", crashing_agent)

    client = TestClient(main_module.app)
    response = client.post(
        "/api/itinerary",
        json={"destinations": ["Chitwan"], "days": 2, "interests": []},
    )

    assert response.status_code == 200
    assert response.text.count('"type": "error"') == 1
