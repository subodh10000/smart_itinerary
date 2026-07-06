from app.corpus import SEARCH_MAX_RESULTS, search_travel_blogs


def test_search_is_capped_and_city_guide_survives() -> None:
    hits = search_travel_blogs("Kathmandu")
    assert 0 < len(hits) <= SEARCH_MAX_RESULTS
    # The csv:// smart guide carries fees/food/events context — it must always
    # rank first so the result cap can never crowd it out.
    assert hits[0]["url"].startswith("csv://city/")


def test_search_alias_resolves() -> None:
    # "Pokhara" entries are partly filed under the Kaski district.
    hits = search_travel_blogs("Pokhara")
    assert hits, "alias search returned nothing"
    assert len(hits) <= SEARCH_MAX_RESULTS


def test_search_unknown_destination_returns_empty() -> None:
    assert search_travel_blogs("Atlantis") == []
