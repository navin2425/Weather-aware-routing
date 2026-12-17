from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from routing.services.checkpoints import RouteCheckpoint, sample_corridor_points
from routing.services.directions import RawRoute
from routing.services.risk import evaluate_checkpoint_risk
from routing.services.weather import (
    HourlyWeatherForecast,
    get_grid_forecast,
    lookup_weather_at_eta,
)

HEATMAP_MAX_HOUR_OFFSET = 48


def _interpolate_series(
    dist_mi: float,
    checkpoints: list[RouteCheckpoint],
    cp_series: list[dict[str, list[float]]],
) -> dict[str, list[float]]:
    """Linearly interpolate hourly risk/weather vectors between bracketing checkpoints."""
    if len(checkpoints) == 1 or dist_mi <= checkpoints[0].distance_from_start_miles:
        return cp_series[0]
    if dist_mi >= checkpoints[-1].distance_from_start_miles:
        return cp_series[-1]

    idx = 0
    while idx < len(checkpoints) - 2 and checkpoints[idx + 1].distance_from_start_miles < dist_mi:
        idx += 1

    d1 = checkpoints[idx].distance_from_start_miles
    d2 = checkpoints[idx + 1].distance_from_start_miles
    span = d2 - d1
    t = ((dist_mi - d1) / span) if span > 0 else 0.0
    t = max(0.0, min(1.0, t))

    s1 = cp_series[idx]
    s2 = cp_series[idx + 1]
    n_hours = min(len(s1["risks"]), len(s2["risks"]))

    return {
        "risks": [round(s1["risks"][h] + (s2["risks"][h] - s1["risks"][h]) * t, 2) for h in range(n_hours)],
        "wind": [round(s1["wind"][h] + (s2["wind"][h] - s1["wind"][h]) * t, 2) for h in range(n_hours)],
        "rain": [round(s1["rain"][h] + (s2["rain"][h] - s1["rain"][h]) * t, 3) for h in range(n_hours)],
        "snow": [round(s1["snow"][h] + (s2["snow"][h] - s1["snow"][h]) * t, 3) for h in range(n_hours)],
    }


def build_corridor_heatmap(
    routes: list[RawRoute],
    checkpoints_by_route: dict[str, list[RouteCheckpoint]],
    forecasts: dict[tuple[float, float], HourlyWeatherForecast],
    departure_datetime: datetime,
    load_weight_lbs: float,
) -> dict[str, Any]:
    """
    Build the 0–48 hour forecast weather risk corridor dataset along all route geometries.
    Evaluates exact checkpoint forecasts for hours 0..48 and interpolates along the corridor
    between checkpoints without making extra Open-Meteo coordinate calls.
    """
    base_dt = (
        departure_datetime.astimezone(timezone.utc)
        if departure_datetime.tzinfo
        else departure_datetime.replace(tzinfo=timezone.utc)
    )

    merged_points: dict[tuple[float, float], dict[str, Any]] = {}

    for route in routes:
        cps = checkpoints_by_route[route.route_id]
        if not cps:
            continue

        cp_series: list[dict[str, list[float]]] = []
        for cp in cps:
            forecast = get_grid_forecast(forecasts, cp.latitude, cp.longitude)
            last_available = forecast.times[-1]
            risks: list[float] = []
            winds: list[float] = []
            rains: list[float] = []
            snows: list[float] = []

            for hour_offset in range(HEATMAP_MAX_HOUR_OFFSET + 1):
                target_dt = base_dt + timedelta(hours=hour_offset)
                if target_dt > last_available + timedelta(minutes=30):
                    break
                obs = lookup_weather_at_eta(forecast, target_dt)
                risk_res = evaluate_checkpoint_risk(
                    wind_mph=obs.wind_speed_mph,
                    rain_in_hr=obs.rain_rate_in_hr,
                    snow_in_hr=obs.snow_rate_in_hr,
                    load_weight_lbs=load_weight_lbs,
                )
                risks.append(float(int(risk_res.final_risk)))
                winds.append(round(obs.wind_speed_mph, 2))
                rains.append(round(obs.rain_rate_in_hr, 3))
                snows.append(round(obs.snow_rate_in_hr, 3))

            cp_series.append({"risks": risks, "wind": winds, "rain": rains, "snow": snows})

        sampled = sample_corridor_points(route, step_miles=12.0)
        for dist_mi, lat, lon in sampled:
            key = (round(lat, 3), round(lon, 3))
            if key in merged_points:
                if route.route_id not in merged_points[key]["route_ids"]:
                    merged_points[key]["route_ids"].append(route.route_id)
                continue

            interp = _interpolate_series(dist_mi, cps, cp_series)
            merged_points[key] = {
                "lat": round(lat, 5),
                "lon": round(lon, 5),
                "distance_from_start_miles": dist_mi,
                "route_ids": [route.route_id],
                "hourly_risks": interp["risks"],
                "hourly_wind_mph": interp["wind"],
                "hourly_rain_in_hr": interp["rain"],
                "hourly_snow_in_hr": interp["snow"],
            }

    points_list = list(merged_points.values())
    available_hours = min((len(p["hourly_risks"]) for p in points_list), default=0)

    return {
        "label": "Forecast weather risk corridor",
        "disclaimer": (
            "Interpolated along route corridors from Open-Meteo hourly checkpoint forecasts. "
            "Represents modeled forecast conditions, not exact roadside sensor observations."
        ),
        "base_datetime": base_dt.isoformat(),
        "max_hour_offset": max(0, available_hours - 1),
        "available_hours": available_hours,
        "points": points_list,
    }
