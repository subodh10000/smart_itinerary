"""Travel corpus built from local JSON data files.

Sources:
  data/tourism_data.json      — 80 rich entries (descriptions, tips, hours, prices)
  data/tourism_data_new.json  — 877 lean entries nationwide (GPS, rating, district)

CORPUS: per-article content for the orchestrator's search/read pipeline.
SPOTS:  structured spot list per destination for scripted (no-API) mode.
"""
import asyncio
import csv
import json
import logging
import math
import os
import re
from pathlib import Path

import httpx

_DATA_DIR = Path(__file__).parent.parent / "data"
_CSV_PLACES = _DATA_DIR / "nepal_tourism_places.csv"
_CSV_FEES = _DATA_DIR / "nepal_tourism_fees.csv"
_CSV_EVENTS = _DATA_DIR / "nepal_tourism_events.csv"
_CSV_FOOD = _DATA_DIR / "nepal_tourism_food.csv"

HTTP_FETCH_TIMEOUT_SECONDS = max(5, int(os.environ.get("NEPTO_HTTP_FETCH_TIMEOUT_SECONDS", "15")))
HTTP_FETCH_RETRIES = max(0, int(os.environ.get("NEPTO_HTTP_FETCH_RETRIES", "2")))
HTTP_FETCH_MAX_CHARS = max(1000, int(os.environ.get("NEPTO_HTTP_FETCH_MAX_CHARS", "6000")))

logger = logging.getLogger(__name__)
_HTTP_CLIENT: httpx.AsyncClient | None = None

# Maps area names from tourism_data.json → canonical destination key
_AREA_TO_DEST: dict[str, str] = {
    "thamel": "Kathmandu",
    "boudha": "Kathmandu",
    "gaushala": "Kathmandu",
    "swayambhu": "Kathmandu",
    "patan": "Kathmandu",
    "kopan": "Kathmandu",
    "bhaktapur": "Kathmandu",
    "changu": "Kathmandu",
    "nagarkot": "Kathmandu",
    "basantapur": "Kathmandu",
    "lakeside": "Pokhara",
    "sarangkot": "Pokhara",
    "sauraha": "Chitwan",
}

# Common user-input destination names → district key in tourism_data_new.json
_DEST_ALIASES: dict[str, str] = {
    "Pokhara": "Kaski",
    "Everest": "Solukhumbu",
    "Everest Base Camp": "Solukhumbu",
    "EBC": "Solukhumbu",
    "Patan": "Lalitpur",
    "Annapurna": "Kaski",
}


def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return round(R * 2 * math.asin(math.sqrt(a)), 1)


def _read_csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [dict(r) for r in csv.DictReader(f)]


def _parse_npr(value: str | None) -> int | None:
    if not value:
        return None
    text = value.strip().lower()
    if text in {"free", "n/a", "na", "-", ""}:
        return 0 if text == "free" else None
    digits = re.sub(r"[^0-9]", "", value)
    return int(digits) if digits else None


def _norm_city(city: str | None) -> str:
    return (city or "").strip().title()


def _norm_name(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def _month_tokens(text: str | None) -> set[str]:
    if not text:
        return set()
    t = text.strip().lower()
    return {t, t[:3]}


def _event_matches_month(event: dict, travel_month: str | None) -> bool:
    if not travel_month:
        return True
    needle = _month_tokens(travel_month)
    return bool(
        needle
        & (
            _month_tokens(event.get("nepali_month"))
            | _month_tokens(event.get("date_2026"))
        )
    )


def _is_stub(description: str) -> bool:
    """True for Wikidata-style stubs like 'X municipality in Y District, Nepal'."""
    d = (description or "").lower()
    return (
        d.endswith("district, nepal")
        or "municipality in" in d
        or "village in" in d
        or "town in" in d
        or "ward in" in d
        or len(description.strip()) < 30
    )


def _spots_from_entries(entries: list[dict]) -> list[dict]:
    """Build a SPOTS list with haversine distances from a sorted entry list."""
    spot_list: list[dict] = []
    prev_lat, prev_lon = None, None
    for e in entries:
        lat = (e.get("location") or {}).get("latitude") or e.get("latitude")
        lon = (e.get("location") or {}).get("longitude") or e.get("longitude")
        dist_km = _haversine(prev_lat, prev_lon, lat, lon) if (lat and lon and prev_lat is not None) else 0.0
        spot_list.append(
            {
                "name": e["name"],
                "description": e.get("description") or e.get("short_description") or "",
                "distance_from_previous_km": dist_km,
            }
        )
        if lat and lon:
            prev_lat, prev_lon = lat, lon
    return spot_list


def _build_corpus_and_spots() -> tuple[dict, dict, dict[str, list[dict]], dict[str, list[dict]], dict[str, list[dict]]]:
    corpus: dict[str, dict] = {}
    spots: dict[str, list[dict]] = {}

    # ── 1. Rich articles + SPOTS from tourism_data.json ─────────────────────
    try:
        with open(_DATA_DIR / "tourism_data.json") as f:
            rich: list[dict] = json.load(f)
    except FileNotFoundError:
        rich = []

    by_rich_dest: dict[str, list[dict]] = {}
    for e in rich:
        area = ((e.get("location") or {}).get("area") or "").strip()
        dest = _AREA_TO_DEST.get(area.lower(), area or "Nepal")

        # Article entry for the orchestrator's read pipeline
        parts = [e.get("description", "").strip()]
        if e.get("highlights"):
            parts.append("Highlights: " + "; ".join(e["highlights"]) + ".")
        if e.get("tips"):
            parts.append("Tips: " + "; ".join(e["tips"]) + ".")
        if e.get("best_time_to_visit"):
            parts.append(f"Best time to visit: {e['best_time_to_visit']}.")
        if e.get("time_needed"):
            parts.append(f"Time needed: {e['time_needed']}.")
        price_notes = (e.get("price_info") or {}).get("notes")
        if price_notes:
            parts.append(f"Pricing: {price_notes}.")
        corpus[f"data://tourism/{e['id']}"] = {
            "destination": dest,
            "title": e["name"],
            "content": "\n".join(p for p in parts if p),
        }

        # Collect for SPOTS (only non-restaurant entries make sense as day stops)
        if e.get("category") != "restaurant":
            by_rich_dest.setdefault(dest, []).append(e)

    # Build SPOTS from rich entries, sorted by google_rating descending
    for dest, entries in by_rich_dest.items():
        entries.sort(key=lambda x: -(x.get("google_rating") or 0))
        spots[dest] = _spots_from_entries(entries)

    # ── 2. SPOTS + guide articles from tourism_data_new.json ─────────────────
    try:
        with open(_DATA_DIR / "tourism_data_new.json") as f:
            lean: list[dict] = json.load(f)
    except FileNotFoundError:
        lean = []

    by_district: dict[str, list[dict]] = {}
    for e in lean:
        dist = (e.get("district") or "Unknown").strip()
        by_district.setdefault(dist, []).append(e)

    covered_dests = {a["destination"].lower() for a in corpus.values()}

    for district, places in by_district.items():
        # Filter out Wikidata stubs (municipalities, villages, etc.)
        quality = [p for p in places if not _is_stub(p.get("description", ""))]
        if not quality:
            quality = places  # fall back to all if everything was filtered

        quality.sort(key=lambda x: -(x.get("rating") or 0))

        # Only add SPOTS if this district isn't already covered by rich data
        if district not in spots:
            spots[district] = _spots_from_entries(quality)

        # Guide article for districts not covered by rich articles
        if district.lower() not in covered_dests:
            top = quality[:6]
            lines = [f"Top attractions in {district}, Nepal:"]
            for p in top:
                lines.append(
                    f"- {p['name']} ({p.get('category', '')}, "
                    f"rating {p.get('rating', 'N/A')}): "
                    f"{p.get('description', '')}"
                )
            corpus[f"data://guide/{district.lower().replace(' ', '-')}"] = {
                "destination": district,
                "title": f"Visitor's Guide to {district}",
                "content": "\n".join(lines),
            }

    # ── 3. CSV enrichment for smart itineraries (places/fees/food/events) ────
    places_rows = _read_csv_rows(_CSV_PLACES)
    fees_rows = _read_csv_rows(_CSV_FEES)
    food_rows = _read_csv_rows(_CSV_FOOD)
    events_rows = _read_csv_rows(_CSV_EVENTS)

    fees_by_city: dict[str, list[dict]] = {}
    for r in fees_rows:
        fees_by_city.setdefault(_norm_city(r.get("city")), []).append(r)

    food_by_city: dict[str, list[dict]] = {}
    for r in food_rows:
        food_by_city.setdefault(_norm_city(r.get("city")), []).append(r)

    events_by_city: dict[str, list[dict]] = {}
    for r in events_rows:
        events_by_city.setdefault(_norm_city(r.get("city")), []).append(r)

    fee_lookup: dict[tuple[str, str], dict] = {}
    for f in fees_rows:
        city = _norm_city(f.get("city"))
        fee_lookup[(city, _norm_name(f.get("item_name")))] = f

    places_by_city: dict[str, list[dict]] = {}
    for r in places_rows:
        city = _norm_city(r.get("city"))
        places_by_city.setdefault(city, []).append(r)

    for city, city_places in places_by_city.items():
        # Prefer CSV places as source of truth for scripted-mode SPOTS in core cities.
        spot_list: list[dict] = []
        for i, p in enumerate(city_places):
            fee = fee_lookup.get((city, _norm_name(p.get("place_name"))), {})
            foreign = _parse_npr(p.get("fee_foreign")) or _parse_npr(fee.get("fee_foreign"))
            saarc = _parse_npr(p.get("fee_saarc")) or _parse_npr(fee.get("fee_saarc"))
            spot_list.append(
                {
                    "name": p.get("place_name") or "Unknown place",
                    "description": p.get("description") or "",
                    "category": p.get("category") or None,
                    "entry_fee_foreign_npr": foreign,
                    "entry_fee_saarc_npr": saarc,
                    "distance_from_previous_km": 0.0 if i == 0 else 2.0,
                }
            )
        if spot_list:
            spots[city] = spot_list

        top_places = city_places[:10]
        lines = [f"Smart itinerary context for {city}, Nepal."]
        lines.append("Places to visit:")
        for p in top_places:
            fee = fee_lookup.get((city, _norm_name(p.get("place_name"))), {})
            foreign = p.get("fee_foreign") or fee.get("fee_foreign") or "N/A"
            saarc = p.get("fee_saarc") or fee.get("fee_saarc") or "N/A"
            lines.append(
                f"- {p.get('place_name')} [{p.get('category', 'General')}]: "
                f"{p.get('description', '')} (fee foreign: {foreign}, SAARC: {saarc})."
            )

        city_fees = fees_by_city.get(city, [])[:10]
        if city_fees:
            lines.append("Important fees and logistics:")
            for f in city_fees:
                lines.append(
                    f"- {f.get('item_name')} [{f.get('tier', 'Fee')}]: "
                    f"foreign {f.get('fee_foreign', 'N/A')}, SAARC {f.get('fee_saarc', 'N/A')}, "
                    f"local {f.get('fee_local', 'N/A')} ({f.get('unit', '')})."
                )

        city_food = food_by_city.get(city, [])[:8]
        if city_food:
            lines.append("Popular local food and drinks:")
            for fd in city_food:
                lines.append(
                    f"- {fd.get('dish_name')} [{fd.get('category', 'Food')}]: "
                    f"{fd.get('description', '')} (dietary: {fd.get('dietary', 'N/A')})."
                )

        city_events = events_by_city.get(city, [])[:8]
        if city_events:
            lines.append("Festivals and events:")
            for ev in city_events:
                lines.append(
                    f"- {ev.get('event_name')} ({ev.get('nepali_month', 'N/A')} / {ev.get('date_2026', 'N/A')}): "
                    f"{ev.get('description', '')}"
                )

        corpus[f"csv://city/{city.lower().replace(' ', '-')}"] = {
            "destination": city,
            "title": f"{city} Smart Travel Guide",
            "content": "\n".join(lines),
        }

        # Keep a few focused place articles so the orchestrator can parallel-read them.
        for p in city_places[:6]:
            pid = p.get("id") or _norm_name(p.get("place_name")).replace(" ", "-")
            fee = fee_lookup.get((city, _norm_name(p.get("place_name"))), {})
            corpus[f"csv://place/{pid.lower()}"] = {
                "destination": city,
                "title": p.get("place_name") or f"{city} place",
                "content": (
                    f"Category: {p.get('category', 'General')}. "
                    f"{p.get('description', '')} "
                    f"Fees — foreign: {p.get('fee_foreign') or fee.get('fee_foreign') or 'N/A'}, "
                    f"SAARC: {p.get('fee_saarc') or fee.get('fee_saarc') or 'N/A'}."
                ),
            }

    # ── 4. Destination aliases (e.g. "Pokhara" → Kaski spots) ───────────────
    for alias, real_district in _DEST_ALIASES.items():
        if real_district in spots and alias not in spots:
            spots[alias] = spots[real_district]

    return corpus, spots, fees_by_city, food_by_city, events_by_city


CORPUS, SPOTS, CITY_FEES, CITY_FOODS, CITY_EVENTS = _build_corpus_and_spots()

SEARCH_MAX_RESULTS = max(1, int(os.environ.get("NEPTO_SEARCH_MAX_RESULTS", "10")))

# Ranked by information density per read: the csv:// city guide carries the
# fees/food/events context, so it must always survive the result cap; rich
# tourism articles beat one-liner place cards and district stubs.
_URL_RANK = ("csv://city/", "data://tourism/", "csv://place/", "data://guide/")


def _url_rank(url: str) -> int:
    for rank, prefix in enumerate(_URL_RANK):
        if url.startswith(prefix):
            return rank
    return len(_URL_RANK)


_DESTINATION_URL_INDEX: dict[str, list[dict]] = {}
for url, article in CORPUS.items():
    key = article["destination"].lower().strip()
    _DESTINATION_URL_INDEX.setdefault(key, []).append(
        {"url": url, "title": article["title"], "snippet": article["content"][:140] + "..."}
    )
for _items in _DESTINATION_URL_INDEX.values():
    _items.sort(key=lambda item: _url_rank(item["url"]))


def get_city_event_highlights(city: str, travel_month: str | None, limit: int = 2) -> list[str]:
    events = [e for e in CITY_EVENTS.get(city.title(), []) if _event_matches_month(e, travel_month)]
    out: list[str] = []
    for ev in events[:limit]:
        out.append(f"{ev.get('event_name')} ({ev.get('date_2026') or ev.get('nepali_month')})")
    return out


def _dest_matches(query: str, entry_dest: str) -> bool:
    """True when the destination query reasonably matches a corpus entry."""
    q, d = query.lower().strip(), entry_dest.lower().strip()
    if q == d:
        return True
    # Alias check: "pokhara" should find entries filed under "kaski"
    real = _DEST_ALIASES.get(query.title())
    if real and real.lower() == d:
        return True
    # Substring: handles "Kathmandu Valley" ↔ "Kathmandu"
    return q in d or d in q


def search_travel_blogs(destination: str) -> list[dict]:
    query = destination.strip()
    hits: list[dict] = []
    seen_urls: set[str] = set()
    for key, items in _DESTINATION_URL_INDEX.items():
        if _dest_matches(query, key):
            for item in items:
                if item["url"] not in seen_urls:
                    seen_urls.add(item["url"])
                    hits.append(item)
    # Global re-rank across matched keys, then cap: fewer, denser reads.
    hits.sort(key=lambda item: _url_rank(item["url"]))
    return hits[:SEARCH_MAX_RESULTS]


def _get_http_client() -> httpx.AsyncClient:
    global _HTTP_CLIENT
    if _HTTP_CLIENT is None:
        _HTTP_CLIENT = httpx.AsyncClient(
            timeout=httpx.Timeout(HTTP_FETCH_TIMEOUT_SECONDS),
            follow_redirects=True,
        )
    return _HTTP_CLIENT


async def close_http_client() -> None:
    global _HTTP_CLIENT
    if _HTTP_CLIENT is not None:
        await _HTTP_CLIENT.aclose()
        _HTTP_CLIENT = None


# Simulated latency for in-corpus fetches: paces the loading-screen animation
# in scripted mode. Set NEPTO_FETCH_DELAY_SECONDS=0 to remove it in live mode.
FETCH_SIMULATED_DELAY_SECONDS = max(0.0, float(os.environ.get("NEPTO_FETCH_DELAY_SECONDS", "0.2")))


async def fetch_article(url: str) -> dict:
    """Return article content. Handles data:// internal URLs and real http(s)."""
    if url in CORPUS:
        if FETCH_SIMULATED_DELAY_SECONDS:
            await asyncio.sleep(FETCH_SIMULATED_DELAY_SECONDS)
        a = CORPUS[url]
        return {"url": url, "title": a["title"], "content": a["content"]}
    if url.startswith(("http://", "https://")) and os.environ.get("NEPTO_ALLOW_REAL_FETCH") == "1":
        http = _get_http_client()
        last_error: Exception | None = None
        for attempt in range(HTTP_FETCH_RETRIES + 1):
            try:
                r = await http.get(url)
                r.raise_for_status()
                text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", r.text, flags=re.S | re.I)
                text = re.sub(r"<[^>]+>", " ", text)
                text = re.sub(r"\s+", " ", text).strip()[:HTTP_FETCH_MAX_CHARS]
                title_match = re.search(r"<title[^>]*>(.*?)</title>", r.text, flags=re.S | re.I)
                title = title_match.group(1).strip() if title_match else url
                return {"url": url, "title": title, "content": text}
            except Exception as e:
                last_error = e
                if attempt >= HTTP_FETCH_RETRIES:
                    break
                delay = 0.5 * (2**attempt)
                logger.warning(
                    "HTTP fetch retry url=%s attempt=%s/%s delay_s=%.1f error=%s",
                    url,
                    attempt + 1,
                    HTTP_FETCH_RETRIES + 1,
                    delay,
                    e,
                )
                await asyncio.sleep(delay)
        raise LookupError(f"cannot fetch {url}: {last_error}")
    raise LookupError(f"cannot fetch {url}")
