from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from django.conf import settings
from django.core.cache import cache
from rest_framework import status

from routing.exceptions import AppAPIError

WEATHER_CACHE_TTL_SECONDS = 1800
OPEN_METEO_BATCH_SIZE = 50


def kmh_to_mph(kmh: float) -> float:
    return kmh * 0.621371


def mm_to_inches(mm: float) -> float:
    return mm / 25.4


def cm_to_inches(cm: float) -> float:
    return cm / 2.54


@dataclass(frozen=True)
class HourlyWeatherForecast:
    times: tuple[datetime, ...]
    wind_mph: tuple[float, ...]
    rain_in_hr: tuple[float, ...]
    snow_in_hr: tuple[float, ...]


@dataclass(frozen=True)
class WeatherObservation:
    wind_speed_mph: float
    rain_rate_in_hr: float
    snow_rate_in_hr: float
    forecast_hour_utc: datetime


def _grid_coord(lat: float, lon: float) -> tuple[float, float]:
    # Round to ~1.1 km (0.01 deg) weather grid for checkpoint fidelity and route-overlap reuse
    return round(lat, 2), round(lon, 2)


def _weather_cache_key(grid_lat: float, grid_lon: float, forecast_days: int) -> str:
    return f"open_meteo:{grid_lat:.2f}:{grid_lon:.2f}:p1:d{forecast_days}"


def validate_departure_window(
    departure_utc: datetime,
    now_utc: datetime | None = None,
) -> None:
    """
    Fail fast when the requested departure date is outside Open-Meteo's
    available forecast window so we never substitute current weather or waste API quota.
    """
    reference = now_utc or datetime.now(timezone.utc)
    dep = (
        departure_utc.astimezone(timezone.utc)
        if departure_utc.tzinfo
        else departure_utc.replace(tzinfo=timezone.utc)
    )
    earliest_allowed = reference.replace(hour=0, minute=0, second=0, microsecond=0)
    latest_allowed = reference + timedelta(days=settings.MAX_DEPARTURE_DAYS_AHEAD)

    if dep < earliest_allowed or dep > latest_allowed:
        raise AppAPIError(
            code="FORECAST_OUT_OF_RANGE",
            message="Weather forecast is not available for the selected departure date.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )


def _parse_utc_hour(iso_str: str) -> datetime:
    cleaned = iso_str.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_location_forecast(payload: dict[str, Any]) -> HourlyWeatherForecast:
    hourly = payload.get("hourly")
    if not isinstance(hourly, dict):
        raise AppAPIError(
            code="WEATHER_API_ERROR",
            message="Malformed response received from Open-Meteo weather service.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )

    raw_times = hourly.get("time")
    raw_wind = hourly.get("wind_speed_10m")
    raw_precip = hourly.get("precipitation")
    raw_snow = hourly.get("snowfall")

    if (
        not isinstance(raw_times, list)
        or not isinstance(raw_wind, list)
        or not isinstance(raw_precip, list)
        or not isinstance(raw_snow, list)
        or len(raw_times) == 0
        or not (len(raw_times) == len(raw_wind) == len(raw_precip) == len(raw_snow))
    ):
        raise AppAPIError(
            code="WEATHER_API_ERROR",
            message="Incomplete hourly weather data returned by Open-Meteo.",
            status_code=status.HTTP_502_BAD_GATEWAY,
        )

    times = tuple(_parse_utc_hour(str(t)) for t in raw_times)
    # Preserve full float precision for deterministic threshold checks; round only for display
    wind_mph = tuple(kmh_to_mph(float(w or 0.0)) for w in raw_wind)
    rain_in_hr = tuple(mm_to_inches(float(p or 0.0)) for p in raw_precip)
    snow_in_hr = tuple(cm_to_inches(float(s or 0.0)) for s in raw_snow)

    return HourlyWeatherForecast(
        times=times,
        wind_mph=wind_mph,
        rain_in_hr=rain_in_hr,
        snow_in_hr=snow_in_hr,
    )


def _serialize_forecast(forecast: HourlyWeatherForecast) -> dict[str, Any]:
    return {
        "times": [dt.isoformat() for dt in forecast.times],
        "wind_mph": list(forecast.wind_mph),
        "rain_in_hr": list(forecast.rain_in_hr),
        "snow_in_hr": list(forecast.snow_in_hr),
    }


def _deserialize_forecast(data: dict[str, Any]) -> HourlyWeatherForecast:
    return HourlyWeatherForecast(
        times=tuple(_parse_utc_hour(t) for t in data["times"]),
        wind_mph=tuple(float(v) for v in data["wind_mph"]),
        rain_in_hr=tuple(float(v) for v in data["rain_in_hr"]),
        snow_in_hr=tuple(float(v) for v in data["snow_in_hr"]),
    )


def fetch_forecasts_for_points(
    points: list[tuple[float, float]],
    client: httpx.Client | None = None,
) -> dict[tuple[float, float], HourlyWeatherForecast]:
    """
    Fetch and cache hourly Open-Meteo forecasts for a set of (lat, lon) coordinates,
    deduplicating nearby grid points and batching cache misses.
    """
    forecast_days = settings.FORECAST_DAYS
    unique_grids = list(dict.fromkeys(_grid_coord(lat, lon) for lat, lon in points))
    forecasts: dict[tuple[float, float], HourlyWeatherForecast] = {}
    missing_grids: list[tuple[float, float]] = []

    for grid in unique_grids:
        cached = cache.get(_weather_cache_key(grid[0], grid[1], forecast_days))
        if cached is not None:
            forecasts[grid] = _deserialize_forecast(cached)
        else:
            missing_grids.append(grid)

    if not missing_grids:
        return forecasts

    owns_client = client is None
    http_client = client or httpx.Client(timeout=settings.EXTERNAL_API_TIMEOUT_SECONDS)
    try:
        for idx in range(0, len(missing_grids), OPEN_METEO_BATCH_SIZE):
            batch = missing_grids[idx : idx + OPEN_METEO_BATCH_SIZE]
            params = {
                "latitude": ",".join(f"{g[0]:.2f}" for g in batch),
                "longitude": ",".join(f"{g[1]:.2f}" for g in batch),
                "hourly": "wind_speed_10m,precipitation,snowfall",
                "timezone": "UTC",
                "past_days": 1,
                "forecast_days": forecast_days,
            }
            payload: Any = None
            for attempt in range(3):
                try:
                    response = http_client.get(settings.OPEN_METEO_BASE_URL, params=params)
                    if response.status_code == 429 and attempt < 2:
                        time.sleep(1.5 * (attempt + 1))
                        continue
                    response.raise_for_status()
                    payload = response.json()
                    break
                except httpx.TimeoutException as exc:
                    raise AppAPIError(
                        code="API_TIMEOUT",
                        message="Timed out while retrieving weather forecasts from Open-Meteo.",
                        status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                    ) from exc
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code == 429:
                        raise AppAPIError(
                            code="WEATHER_RATE_LIMITED",
                            message="Weather service is temporarily rate-limited. Please wait a moment and try again.",
                            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        ) from exc
                    raise AppAPIError(
                        code="WEATHER_API_ERROR",
                        message="Unable to retrieve weather forecast data from Open-Meteo.",
                        status_code=status.HTTP_502_BAD_GATEWAY,
                    ) from exc
                except (httpx.RequestError, ValueError) as exc:
                    raise AppAPIError(
                        code="WEATHER_API_ERROR",
                        message="Unable to connect to Open-Meteo weather service.",
                        status_code=status.HTTP_502_BAD_GATEWAY,
                    ) from exc

            if len(batch) == 1:
                items = [payload] if isinstance(payload, dict) else payload
            else:
                items = payload

            if not isinstance(items, list) or len(items) != len(batch):
                raise AppAPIError(
                    code="WEATHER_API_ERROR",
                    message="Unexpected batch response format from Open-Meteo.",
                    status_code=status.HTTP_502_BAD_GATEWAY,
                )

            for grid, loc_payload in zip(batch, items):
                forecast = _parse_location_forecast(loc_payload)
                forecasts[grid] = forecast
                cache.set(
                    _weather_cache_key(grid[0], grid[1], forecast_days),
                    _serialize_forecast(forecast),
                    WEATHER_CACHE_TTL_SECONDS,
                )
    finally:
        if owns_client:
            http_client.close()

    return forecasts


def lookup_weather_at_eta(
    forecast: HourlyWeatherForecast,
    eta_utc: datetime,
) -> WeatherObservation:
    """
    Find the hourly forecast observation closest to `eta_utc`.
    Raises FORECAST_OUT_OF_RANGE if `eta_utc` falls outside the available forecast window.
    """
    eta = eta_utc.astimezone(timezone.utc) if eta_utc.tzinfo else eta_utc.replace(tzinfo=timezone.utc)
    first_hour = forecast.times[0]
    last_hour = forecast.times[-1]

    if eta < first_hour - timedelta(minutes=30) or eta > last_hour + timedelta(minutes=30):
        raise AppAPIError(
            code="FORECAST_OUT_OF_RANGE",
            message="Weather forecast is not available for the selected departure date.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    best_idx = 0
    best_diff = abs((forecast.times[0] - eta).total_seconds())
    for idx, f_time in enumerate(forecast.times[1:], start=1):
        diff = abs((f_time - eta).total_seconds())
        if diff < best_diff:
            best_diff = diff
            best_idx = idx

    return WeatherObservation(
        wind_speed_mph=forecast.wind_mph[best_idx],
        rain_rate_in_hr=forecast.rain_in_hr[best_idx],
        snow_rate_in_hr=forecast.snow_in_hr[best_idx],
        forecast_hour_utc=forecast.times[best_idx],
    )


def get_grid_forecast(
    forecasts: dict[tuple[float, float], HourlyWeatherForecast],
    lat: float,
    lon: float,
) -> HourlyWeatherForecast:
    return forecasts[_grid_coord(lat, lon)]
