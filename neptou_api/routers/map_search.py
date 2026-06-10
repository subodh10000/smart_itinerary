from typing import List

from fastapi import APIRouter, Query

from neptou_api.database import fetch_all_places, fetch_places_by_geohash_prefix
from neptou_api.schemas import MapSearchResponse, PlaceLocation

router = APIRouter(prefix="/api", tags=["map"])


# Sync defs: FastAPI runs them in the threadpool, keeping blocking psycopg2
# calls off the event loop.
@router.get("/places", response_model=MapSearchResponse)
def all_places() -> MapSearchResponse:
    rows = fetch_all_places()
    results: List[PlaceLocation] = [
        PlaceLocation(
            id=str(row["id"]),
            name=row["name"],
            description=row["description"],
            latitude=float(row["latitude"]) if row["latitude"] is not None else 0.0,
            longitude=float(row["longitude"]) if row["longitude"] is not None else 0.0,
            geohash=row["geohash"] or "",
        )
        for row in rows
    ]
    return MapSearchResponse(count=len(results), results=results)


@router.get("/map/search", response_model=MapSearchResponse)
def search_places(hash_prefix: str = Query(..., min_length=1)) -> MapSearchResponse:
    rows = fetch_places_by_geohash_prefix(hash_prefix)

    results: List[PlaceLocation] = []
    for row in rows:
        results.append(
            PlaceLocation(
                id=str(row["id"]),
                name=row["name"],
                description=row["description"],
                latitude=float(row["latitude"]) if row["latitude"] is not None else 0.0,
                longitude=float(row["longitude"]) if row["longitude"] is not None else 0.0,
                geohash=row["geohash"],
            )
        )

    return MapSearchResponse(count=len(results), results=results)
