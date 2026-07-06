import asyncio
from types import SimpleNamespace

from app.orchestrator import _orchestrator_turn


class FakeStream:
    def __init__(self, message):
        self._message = message

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def get_final_message(self):
        return self._message


class FakeClient:
    def __init__(self):
        self.options = None
        self.stream_kwargs = None
        self._message = SimpleNamespace(
            stop_reason="end_turn",
            content=[],
            usage=SimpleNamespace(input_tokens=10, cache_read_input_tokens=5, output_tokens=3),
        )

    def with_options(self, **kwargs):
        self.options = kwargs
        return self

    @property
    def messages(self):
        outer = self

        class _Messages:
            def stream(self, **kwargs):
                outer.stream_kwargs = kwargs
                return FakeStream(outer._message)

        return _Messages()


def test_orchestrator_turn_uses_sdk_retries_streaming_and_caching() -> None:
    fake = FakeClient()
    history = [{"role": "user", "content": "plan a trip"}]

    resp = asyncio.run(_orchestrator_turn(fake, history, "req-1"))

    assert resp.stop_reason == "end_turn"
    # Single retry layer: SDK-native timeout + max_retries, no hand-rolled loop.
    assert set(fake.options) == {"timeout", "max_retries"}
    # Adaptive thinking guards against strict-JSON degeneration on long submits.
    assert fake.stream_kwargs["thinking"] == {"type": "adaptive"}
    # Prompt caching: stable system-block breakpoint + top-level auto-caching.
    assert fake.stream_kwargs["cache_control"] == {"type": "ephemeral"}
    system = fake.stream_kwargs["system"]
    assert isinstance(system, list) and system[-1]["cache_control"] == {"type": "ephemeral"}
    assert fake.stream_kwargs["messages"] is history
