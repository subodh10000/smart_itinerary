"""Progress bus: the server side of the send_to_user tool.

The agent (or a tool handler) pushes events; the SSE endpoint drains them.
Every status string pushed here is delivered verbatim to the client.

Lifecycle rules (Phase 1 hardening):
- No producer ever blocks on the queue: when full, the oldest *status* is
  dropped to make room. Terminal events therefore always fit.
- Terminal events (error/itinerary) are idempotent — the first one wins.
  This lets the most specific error message win regardless of teardown order.
- After close(), every send is a no-op; there is exactly one close sentinel.
- The bus is owned by the request handler: only main._run_guarded closes it.
"""
import asyncio
import logging
import os

_CLOSE = object()
PROGRESS_QUEUE_MAXSIZE = max(16, int(os.environ.get("NEPTO_PROGRESS_QUEUE_MAXSIZE", "256")))

logger = logging.getLogger(__name__)


class ProgressBus:
    def __init__(self) -> None:
        self._q: asyncio.Queue = asyncio.Queue(maxsize=PROGRESS_QUEUE_MAXSIZE)
        self._terminal_sent = False
        self._closed = False

    def _put_dropping_oldest(self, item) -> None:
        """Non-blocking put; evicts the oldest queued event when full.

        Statuses are enqueued before any terminal event, so eviction consumes
        statuses first and a queued terminal event is never displaced.
        """
        while True:
            try:
                self._q.put_nowait(item)
                return
            except asyncio.QueueFull:
                try:
                    self._q.get_nowait()
                    logger.debug("Progress queue full; dropped oldest event")
                except asyncio.QueueEmpty:
                    continue

    async def send(self, message: str) -> None:
        if self._closed or self._terminal_sent:
            return
        self._put_dropping_oldest({"type": "status", "message": message})

    async def error(self, message: str) -> None:
        if self._closed or self._terminal_sent:
            return
        self._terminal_sent = True
        self._put_dropping_oldest({"type": "error", "message": message})

    async def itinerary(self, data: dict) -> None:
        if self._closed or self._terminal_sent:
            return
        self._terminal_sent = True
        self._put_dropping_oldest({"type": "itinerary", "data": data})

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if not self._terminal_sent:
            self._terminal_sent = True
            self._put_dropping_oldest(
                {"type": "error", "message": "Planner ended unexpectedly before producing an itinerary."}
            )
        self._put_dropping_oldest(_CLOSE)

    async def next_event(self) -> dict | None:
        """Await one event; None means the bus is closed.

        Cancellation-safe for keepalive timeouts: unlike cancelling an async
        generator's __anext__ (which finalizes the generator), cancelling this
        coroutine leaves the queue intact — asyncio.Queue.get never drops an
        item on cancellation, so the next call resumes cleanly.
        """
        item = await self._q.get()
        return None if item is _CLOSE else item

    async def events(self):
        while True:
            item = await self.next_event()
            if item is None:
                return
            yield item
