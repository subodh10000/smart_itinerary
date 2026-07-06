import json

import pytest
from pydantic import ValidationError

from app.models import Itinerary, ItineraryRequest, itinerary_tool_schema


def test_itinerary_request_accepts_travel_month_and_lodging() -> None:
    req = ItineraryRequest(
        destinations=["Kathmandu", "Pokhara"],
        days=5,
        interests=["culture", "food"],
        travel_month="October",
        lodging_preference="Hotel",
    )
    assert req.travel_month == "October"
    assert req.lodging_preference == "Hotel"


def test_itinerary_request_limits_destination_count() -> None:
    with pytest.raises(ValidationError):
        ItineraryRequest(
            destinations=["D1", "D2", "D3", "D4", "D5", "D6", "D7"],
            days=4,
        )


def test_destinations_are_deduped_case_insensitively() -> None:
    req = ItineraryRequest(destinations=["Kathmandu", "kathmandu ", "Pokhara"], days=3)
    assert req.destinations == ["Kathmandu", "Pokhara"]


def test_blank_destination_rejected() -> None:
    with pytest.raises(ValidationError):
        ItineraryRequest(destinations=["   "], days=3)


def _day(day: int, distances: list[float], cost: int | None) -> dict:
    return {
        "day": day,
        "location": "Kathmandu",
        "spots": [
            {"name": f"Spot {i}", "description": "d", "distance_from_previous_km": km}
            for i, km in enumerate(distances)
        ],
        "total_distance_km": 999.9,  # wrong on purpose — must be recomputed
        "estimated_day_cost_npr": cost,
    }


def test_day_total_distance_is_derived_from_spots() -> None:
    it = Itinerary.model_validate({"summary": "s", "days": [_day(1, [0, 3.2, 4.1], 500)]})
    assert it.days[0].total_distance_km == 7.3


def test_trip_cost_is_sum_when_all_days_priced() -> None:
    it = Itinerary.model_validate(
        {"summary": "s", "days": [_day(1, [0], 500), _day(2, [0], 700)], "estimated_total_cost_npr": 1}
    )
    assert it.estimated_total_cost_npr == 1200

    partial = Itinerary.model_validate(
        {"summary": "s", "days": [_day(1, [0], 500), _day(2, [0], None)], "estimated_total_cost_npr": 800}
    )
    assert partial.estimated_total_cost_npr == 800  # left as provided


def test_tool_schema_has_no_unsupported_constraints() -> None:
    text = json.dumps(itinerary_tool_schema())
    for keyword in ("minLength", "maxLength", "pattern", "minimum", "maximum", "minItems", "maxItems"):
        assert f'"{keyword}"' not in text, keyword
    assert '"additionalProperties": false' in text
