from __future__ import annotations

import hashlib
from dataclasses import dataclass
from urllib.parse import quote

import httpx
from django.conf import settings
from django.core.cache import cache
from rest_framework import status

from routing.exceptions import AppAPIError

GEOCODING_CACHE_TTL_SECONDS = 3600


@dataclass(frozen=True)
class GeocodedLocation:
    query: str
    place_name: str
    latitude: float
    longitude: float


def _cache_key(role: str, query: str) -> str:
    normalized = f"{role}:{query.strip().lower()}"
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:24]
    return f"geocode:{digest}"


def geocode_place(
    query: str,
    role: str = "location",
    client: httpx.Client | None = None,
) -> GeocodedLocation:
    """Resolve a human-readable address or city into coordinates via Mapbox Geocoding API."""
    cleaned = query.strip()
    if not cleaned:
        raise AppAPIError(
            code="VALIDATION_ERROR",
            message=f"{role.capitalize()} is required.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    key = _cache_key(role, cleaned)
    cached = cache.get(key)
    if cached is not None:
        return GeocodedLocation(**cached)

    token = settings.MAPBOX_ACCESS_TOKEN
    if not token:
        raise AppAPIError(
            code="CONFIGURATION_ERROR",
            message="Mapbox access token is not configured on the server.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    url = f"https://api.mapbox.com/geocoding/v5/mapbox.places/{quote(cleaned)}.json"
    params = {
        "access_token": token,
        "limit": 1,
        "types": "address,place,locality,postcode,region,poi,neighborhood,district",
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
            message=f"Timed out while geocoding {role}. Please try again.",
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        ) from exc
    except httpx.HTTPStatusError as exc:
        raise AppAPIError(
            code="GEOCODING_API_ERROR",
            message=f"Unable to geocode {role} due to an upstream Mapbox service error.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        ) from exc
    except (httpx.RequestError, ValueError) as exc:
        raise AppAPIError(
            code="GEOCODING_API_ERROR",
            message=f"Unable to connect to geocoding service for {role}.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        ) from exc
    finally:
        if owns_client:
            http_client.close()

    features = payload.get("features") if isinstance(payload, dict) else None
    if not isinstance(features, list) or len(features) == 0:
        raise AppAPIError(
            code="GEOCODING_NOT_FOUND",
            message=f"No matching location was found for {role}: '{cleaned}'. Please enter a more specific city, address, or ZIP code.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    top_feature = features[0]
    relevance = top_feature.get("relevance")
    if relevance is not None and float(relevance) < 0.55:
        raise AppAPIError(
            code="GEOCODING_NOT_FOUND",
            message=f"No matching location was found for {role}: '{cleaned}'. Please enter a more specific city, address, or ZIP code.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    center = top_feature.get("center")
    if not isinstance(center, list) or len(center) < 2:
        raise AppAPIError(
            code="GEOCODING_API_ERROR",
            message=f"Malformed geocoding response received for {role}.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )

    lon, lat = float(center[0]), float(center[1])
    place_name = str(top_feature.get("place_name") or cleaned)

    location = GeocodedLocation(
        query=cleaned,
        place_name=place_name,
        latitude=lat,
        longitude=lon,
    )
    cache.set(
        key,
        {
            "query": location.query,
            "place_name": location.place_name,
            "latitude": location.latitude,
            "longitude": location.longitude,
        },
        GEOCODING_CACHE_TTL_SECONDS,
    )
    return location
