import asyncio

from app.models import ItineraryRequest
from app.orchestrator import TOOL_MAX_URLS, _handle_tool
from app.progress import ProgressBus


class DummyBlock:
    def __init__(self, tool_use_id: str, name: str, input_data: dict):
        self.id = tool_use_id
        self.name = name
        self.input = input_data


def test_read_articles_rejects_excessive_urls() -> None:
    block = DummyBlock(
        tool_use_id="t1",
        name="read_articles",
        input_data={"urls": [f"data://x/{i}" for i in range(TOOL_MAX_URLS + 1)]},
    )
    state = {"successful_reads": 0, "itinerary": None}
    req = ItineraryRequest(destinations=["Kathmandu"], days=3)
    bus = ProgressBus()

    result = asyncio.run(_handle_tool(block, client=None, bus=bus, state=state, req=req, request_id="req-test"))

    assert result["is_error"] is True
    assert "at most" in result["content"]
