import asyncio

from fastapi.testclient import TestClient

import app.main as main_module


def test_unknown_api_route_is_404_not_spa() -> None:
    client = TestClient(main_module.app)
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
    assert "Unknown API endpoint" in response.text


def test_spa_fallback_serves_index_for_app_routes() -> None:
    client = TestClient(main_module.app)
    response = client.get("/some/frontend/route")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_keepalive_pings_flow_during_quiet_agent(monkeypatch) -> None:
    """A silent stretch longer than the keepalive interval must emit ping
    comment frames, and the stream must still terminate cleanly."""

    async def quiet_agent(req, bus, request_id=None):
        await asyncio.sleep(1.0)  # several keepalive intervals of silence
        await bus.itinerary({"summary": "s", "days": []})

    monkeypatch.setattr(main_module, "SSE_KEEPALIVE_SECONDS", 0.2)
    monkeypatch.setattr(main_module, "run_agent", quiet_agent)

    client = TestClient(main_module.app)
    response = client.post(
        "/api/itinerary",
        json={"destinations": ["Kathmandu"], "days": 1, "interests": []},
    )

    assert response.status_code == 200
    assert ": ping" in response.text
    assert '"type": "itinerary"' in response.text
