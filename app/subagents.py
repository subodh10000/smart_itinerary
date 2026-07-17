"""Parallel article-reader subagents.

Delegation contract: the orchestrator hands over a list of URLs via its
read_articles tool. Each URL is assigned to one subagent; all subagents run
concurrently (asyncio.gather). A subagent:
  1. scrapes its URL (corpus.fetch_article),
  2. only on a successful fetch emits the verbatim status "Reading {title}"
     — this is enforced here in code, so a "Reading ..." status can never
     be broadcast for a page that was not actually retrieved,
  3. summarizes the article with a small, fast model,
  4. returns {url, title, summary} (or {url, error} on failure).
"""
import asyncio
import logging
import os
from . import appcache

from anthropic import AsyncAnthropic

from .corpus import fetch_article
from .progress import ProgressBus

READER_MODEL = os.environ.get("NEPTO_READER_MODEL", "claude-haiku-4-5")
# Process-wide cap on concurrent reader calls, across ALL in-flight runs.
# (Previously per-call, so real parallelism was this × concurrent itineraries.)
READER_MAX_PARALLEL = max(1, int(os.environ.get("NEPTO_READER_MAX_PARALLEL", "6")))
# Both handled by the SDK: max_retries covers only retryable failures
# (408/409/429/5xx, connection errors) with backoff; 4xx are never retried.
READER_MAX_RETRIES = max(0, int(os.environ.get("NEPTO_READER_MAX_RETRIES", "2")))
READER_CALL_TIMEOUT_SECONDS = max(5, int(os.environ.get("NEPTO_READER_TIMEOUT_SECONDS", "45")))

logger = logging.getLogger(__name__)

READER_SYSTEM = (
    "You are a travel-article reader subagent. You receive one article about a "
    "Nepal destination. Extract only facts stated in the article: the spots "
    "worth visiting, distances between them (km), suggested timing, and "
    "practical tips. Return a compact bullet summary. Never invent spots or "
    "distances that are not in the text."
)


async def _read_one(
    client: AsyncAnthropic | None, bus: ProgressBus, url: str, request_id: str | None = None
) -> dict:
    try:
        article = await fetch_article(url)
    except Exception as e:
        # Grounding: fetch failed, so no "Reading ..." status is emitted.
        logger.warning("Article fetch failed request_id=%s url=%s error=%s", request_id, url, e)
        return {"url": url, "error": str(e)}

    await bus.send(f"Reading {article['title']}")

    if client is None:  # scripted mode — pass raw text through
        return {"url": url, "title": article["title"], "summary": article["content"]}
    
    cached = await appcache.get_article_summary(url)
    if cached is not None:
        return {"url": url, "title": cached["title"], "summary": cached["summary"]}
    
    try:
        resp = await client.with_options(
            timeout=READER_CALL_TIMEOUT_SECONDS,
            max_retries=READER_MAX_RETRIES,
        ).messages.create(
            model=READER_MODEL,
            max_tokens=1024,
            system=READER_SYSTEM,
            messages=[{
                "role": "user",
                "content": f"Article: {article['title']}\n\n{article['content']}",
            }],
        )
    except Exception as e:
        # Per-article fault isolation: a failed summary becomes an error
        # entry in the tool result, never a crashed run.
        logger.error("Reader failed request_id=%s url=%s error=%s", request_id, url, e)
        return {"url": url, "title": article["title"], "error": str(e)}

    summary = next((b.text for b in resp.content if b.type == "text"), "")
    await appcache.set_article_summary(url, article["title"], summary)
    return {"url": url, "title": article["title"], "summary": summary}



# asyncio primitives bind to the loop they're first awaited on, so the shared
# limiter is keyed per event loop: in production (one uvicorn loop) that means
# one process-wide semaphore governing total reader parallelism.
_limiters: dict[asyncio.AbstractEventLoop, asyncio.Semaphore] = {}


def _reader_limiter() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    limiter = _limiters.get(loop)
    if limiter is None:
        limiter = asyncio.Semaphore(READER_MAX_PARALLEL)
        _limiters[loop] = limiter
    return limiter


async def read_articles_in_parallel(
    client: AsyncAnthropic | None, bus: ProgressBus, urls: list[str], request_id: str | None = None
) -> list[dict]:
    """Fan out: one subagent per URL, bounded by the process-wide limiter."""
    unique_urls = list(dict.fromkeys(urls))
    limiter = _reader_limiter()

    async def _guarded_read(url: str) -> dict:
        async with limiter:
            return await _read_one(client, bus, url, request_id=request_id)

    return list(await asyncio.gather(*(_guarded_read(u) for u in unique_urls)))
