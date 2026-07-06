from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

# Bounded item types: whitespace-only entries fail after config stripping.
DestinationName = Annotated[str, StringConstraints(min_length=1, max_length=64)]
InterestTag = Annotated[str, StringConstraints(min_length=1, max_length=32)]


class Spot(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=200)
    description: str = Field(max_length=1000)
    category: str | None = None
    entry_fee_foreign_npr: int | None = Field(default=None, ge=0)
    entry_fee_saarc_npr: int | None = Field(default=None, ge=0)
    distance_from_previous_km: float = Field(ge=0)


class DayPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    day: int = Field(ge=1)
    location: str = Field(min_length=1, max_length=100)
    spots: list[Spot] = Field(min_length=1, max_length=12)
    total_distance_km: float = Field(ge=0)
    food_recommendations: list[str] = Field(default_factory=list, max_length=6)
    event_highlights: list[str] = Field(default_factory=list, max_length=6)
    estimated_day_cost_npr: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _derive_total_distance(self) -> "DayPlan":
        # Derived field: recompute from spots so the day header can never
        # contradict the per-spot distances shown beneath it.
        self.total_distance_km = round(sum(s.distance_from_previous_km for s in self.spots), 1)
        return self


class Itinerary(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    summary: str = Field(min_length=1, max_length=4000)
    days: list[DayPlan] = Field(min_length=1, max_length=30)
    estimated_total_cost_npr: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _derive_total_cost(self) -> "Itinerary":
        # If every day carries a cost, the trip total is their sum; otherwise
        # keep whatever was provided (possibly None).
        day_costs = [d.estimated_day_cost_npr for d in self.days]
        if all(c is not None for c in day_costs):
            self.estimated_total_cost_npr = sum(day_costs)
        return self


class ItineraryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    destinations: list[DestinationName] = Field(
        min_length=1,
        max_length=6,
        examples=[["Kathmandu", "Pokhara", "Chitwan"]],
        description="Preferred destinations (up to 6).",
    )
    days: int = Field(default=5, ge=1, le=21)
    interests: list[InterestTag] = Field(
        default_factory=list,
        max_length=12,
        examples=[["temples", "wildlife"]],
        description="Optional interest tags (up to 12).",
    )
    travel_month: str | None = Field(
        default=None,
        max_length=32,
        examples=["October", "Magh"],
        description="Optional travel month in English (e.g., October) or Nepali month (e.g., Magh).",
    )
    lodging_preference: str | None = Field(
        default=None,
        max_length=64,
        description="Optional lodging style selected by the traveler.",
    )

    @field_validator("destinations", mode="after")
    @classmethod
    def _dedupe_destinations(cls, v: list[str]) -> list[str]:
        # "Kathmandu, kathmandu" must not trigger two identical searches.
        seen: set[str] = set()
        out: list[str] = []
        for dest in v:
            key = dest.casefold()
            if key not in seen:
                seen.add(key)
                out.append(dest)
        return out


def itinerary_tool_schema() -> dict:
    """Single source of truth for submit_itinerary tool validation schema."""
    schema = Itinerary.model_json_schema()

    # Anthropic strict tool schemas reject numeric bounds AND string/array
    # constraints — strip them all; pydantic still enforces everything above
    # server-side when the submitted plan is model_validate()d.
    unsupported_keys = {
        "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum",
        "minLength", "maxLength", "pattern",
        "minItems", "maxItems",
    }

    def _sanitize(value):
        if isinstance(value, dict):
            return {k: _sanitize(v) for k, v in value.items() if k not in unsupported_keys}
        if isinstance(value, list):
            return [_sanitize(v) for v in value]
        return value

    return _sanitize(schema)
