from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx
from django.conf import settings
from django.core.cache import cache
from rest_framework import status

from routing.exceptions import AppAPIError
from routing.services.geocoding import GeocodedLocation

DIRECTIONS_CACHE_TTL_SECONDS = 900
METERS_PER_MILE = 1609.344
SECONDS_PER_MINUTE = 60.0
ROUTE_LABELS = ("Route A", "Route B", "Route C")


@dataclass(frozen=True)
class RawRoute:
    route_id: str
    route_name: str
    distance_miles: float
    duration_minutes: float
    geometry: dict[str, Any]
    legs: list[dict[str, Any]]


def meters_to_miles(meters: float) -> float:
    return meters / METERS_PER_MILE


def seconds_to_minutes(seconds: float) -> float:
    return seconds / SECONDS_PER_MINUTE


def _directions_cache_key(origin: GeocodedLocation, destination: GeocodedLocation) -> str:
    return (
        f"directions:{origin.latitude:.4f},{origin.longitude:.4f}"
        f"->{destination.latitude:.4f},{destination.longitude:.4f}"
    )


def _format_route_name(index: int, legs: list[dict[str, Any]]) -> str:
    base = ROUTE_LABELS[index] if index < len(ROUTE_LABELS) else f"Route {index + 1}"
    summaries = [str(leg.get("summary") or "").strip() for leg in legs if leg.get("summary")]
    via = ", ".join(dict.fromkeys(s for s in summaries if s))
    return f"{base} (via {via})" if via else base


def fetch_driving_routes(
    origin: GeocodedLocation,
    destination: GeocodedLocation,
    client: httpx.Client | None = None,
) -> list[RawRoute]:
    """Fetch up to 3 real driving route alternatives from Mapbox Directions API."""
    key = _directions_cache_key(origin, destination)
    cached = cache.get(key)
    if cached is not None:
        return [RawRoute(**item) for item in cached]

    token = settings.MAPBOX_ACCESS_TOKEN
    if not token:
        raise AppAPIError(
            code="CONFIGURATION_ERROR",
            message="Mapbox access token is not configured on the server.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    coordinates = f"{origin.longitude},{origin.latitude};{destination.longitude},{destination.latitude}"
    url = f"https://api.mapbox.com/directions/v5/mapbox/driving/{coordinates}"
    params = {
        "access_token": token,
        "alternatives": "true",
        "overview": "full",
        "geometries": "geojson",
        "annotations": "distance,duration",
        "steps": "true",
    }

    owns_client = client is None
    http_client = client or httpx.Client(timeout=settings.EXTERNAL_API_TIMEOUT_SECONDS)
    try:
        response = http_client.get(url, params=params)
        response.raise_for_status()
        payload = response.json()
    except httpx.TimeoutException as exc:
        raise AppAPIError(
            code="API_TIMEOUT",
            message="Timed out while fetching driving routes from Mapbox.",
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        ) from exc
    except httpx.HTTPStatusError as exc:
        raise AppAPIError(
            code="ROUTING_API_ERROR",
            message="Unable to retrieve routes from Mapbox Directions API.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        ) from exc
    except (httpx.RequestError, ValueError) as exc:
        raise AppAPIError(
            code="ROUTING_API_ERROR",
            message="Unable to connect to Mapbox Directions API.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        ) from exc
    finally:
        if owns_client:
            http_client.close()

    if not isinstance(payload, dict) or payload.get("code") != "Ok":
        code = payload.get("code") if isinstance(payload, dict) else None
        if code in ("NoRoute", "NoSegment"):
            raise AppAPIError(
                code="ROUTING_NOT_FOUND",
                message="No drivable route was found between the specified origin and destination.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        raise AppAPIError(
            code="ROUTING_API_ERROR",
            message="Mapbox Directions returned an invalid routing response.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )

    raw_routes = payload.get("routes")
    if not isinstance(raw_routes, list) or len(raw_routes) == 0:
        raise AppAPIError(
            code="ROUTING_NOT_FOUND",
            message="No drivable route was found between the specified origin and destination.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    parsed_routes: list[RawRoute] = []
    for idx, route in enumerate(raw_routes[:3]):
        geometry = route.get("geometry")
        coords = geometry.get("coordinates") if isinstance(geometry, dict) else None
        if not isinstance(coords, list) or len(coords) < 2:
            continue

        legs = route.get("legs") if isinstance(route.get("legs"), list) else []
        distance_miles = round(meters_to_miles(float(route.get("distance", 0.0))), 2)
        duration_minutes = round(seconds_to_minutes(float(route.get("duration", 0.0))), 2)

        parsed_routes.append(
            RawRoute(
                route_id=f"route-{idx + 1}",
                route_name=_format_route_name(idx, legs),
                distance_miles=distance_miles,
                duration_minutes=duration_minutes,
                geometry=geometry,
                legs=legs,
            )
        )

    if not parsed_routes:
        raise AppAPIError(
            code="ROUTING_API_ERROR",
            message="Mapbox Directions returned route geometries that could not be parsed.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )

    cache.set(
        key,
        [
            {
                "route_id": r.route_id,
                "route_name": r.route_name,
                "distance_miles": r.distance_miles,
                "duration_minutes": r.duration_minutes,
                "geometry": r.geometry,
                "legs": r.legs,
            }
            for r in parsed_routes
        ],
        DIRECTIONS_CACHE_TTL_SECONDS,
    )
    return parsed_routes
