from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from routing.services.checkpoints import generate_checkpoints
from routing.services.directions import fetch_driving_routes
from routing.services.geocoding import geocode_place
from routing.services.heatmap import build_corridor_heatmap
from routing.services.ranking import (
    RECOMMENDATION_EXPLANATION,
    rank_route_summaries,
    summarize_route,
)
from routing.services.risk import evaluate_checkpoint_risk, risk_label
from routing.services.weather import (
    fetch_forecasts_for_points,
    get_grid_forecast,
    lookup_weather_at_eta,
    validate_departure_window,
)


def analyze_truck_routes(
    *,
    origin: str,
    destination: str,
    departure_datetime: datetime,
    load_weight_lbs: float,
    checkpoint_interval_miles: int = 25,
) -> dict[str, Any]:
    """
    End-to-end authoritative route weather risk analysis:
      1. Geocode origin & destination
      2. Fetch up to 3 real driving routes
      3. Generate checkpoints along actual route geometries with ETAs
      4. Batch-fetch Open-Meteo hourly forecasts for all checkpoints & corridor points
      5. Evaluate weather risk + truck load rules at each checkpoint ETA
      6. Summarize segment miles & rank routes lexicographically
      7. Build 0–48 hour corridor heatmap payload
    """
    departure_utc = (
        departure_datetime.astimezone(timezone.utc)
        if departure_datetime.tzinfo
        else departure_datetime.replace(tzinfo=timezone.utc)
    )
    validate_departure_window(departure_utc)

    origin_loc = geocode_place(origin, role="origin")
    dest_loc = geocode_place(destination, role="destination")
    raw_routes = fetch_driving_routes(origin_loc, dest_loc)

    checkpoints_by_route = {
        route.route_id: generate_checkpoints(
            route=route,
            departure_datetime=departure_utc,
            interval_miles=checkpoint_interval_miles,
        )
        for route in raw_routes
    }

    # Collect checkpoint coordinates to batch-fetch Open-Meteo forecasts once
    all_coords: list[tuple[float, float]] = [
        (cp.latitude, cp.longitude)
        for cps in checkpoints_by_route.values()
        for cp in cps
    ]

    forecasts = fetch_forecasts_for_points(all_coords)

    analyzed_routes: list[dict[str, Any]] = []
    summary_pairs: list[tuple[str, Any]] = []

    for route in raw_routes:
        cps = checkpoints_by_route[route.route_id]
        checkpoint_payloads: list[dict[str, Any]] = []
        final_risks = []

        for cp in cps:
            forecast = get_grid_forecast(forecasts, cp.latitude, cp.longitude)
            obs = lookup_weather_at_eta(forecast, cp.estimated_arrival_time)
            risk_res = evaluate_checkpoint_risk(
                wind_mph=obs.wind_speed_mph,
                rain_in_hr=obs.rain_rate_in_hr,
                snow_in_hr=obs.snow_rate_in_hr,
                load_weight_lbs=load_weight_lbs,
            )
            final_risks.append(risk_res.final_risk)

            checkpoint_payloads.append(
                {
                    "checkpoint_id": cp.checkpoint_id,
                    "route_id": cp.route_id,
                    "sequence": cp.sequence,
                    "is_origin": cp.is_origin,
                    "is_destination": cp.is_destination,
                    "distance_from_start_miles": cp.distance_from_start_miles,
                    "elapsed_minutes": cp.elapsed_minutes,
                    "latitude": cp.latitude,
                    "longitude": cp.longitude,
                    "estimated_arrival_time": cp.estimated_arrival_time.isoformat(),
                    "forecast_hour_utc": obs.forecast_hour_utc.isoformat(),
                    "wind_speed_mph": round(obs.wind_speed_mph, 2),
                    "rain_rate_in_hr": round(obs.rain_rate_in_hr, 3),
                    "snow_rate_in_hr": round(obs.snow_rate_in_hr, 3),
                    "wind_risk": int(risk_res.wind_risk),
                    "wind_risk_label": risk_label(risk_res.wind_risk),
                    "rain_risk": int(risk_res.rain_risk),
                    "rain_risk_label": risk_label(risk_res.rain_risk),
                    "snow_risk": int(risk_res.snow_risk),
                    "snow_risk_label": risk_label(risk_res.snow_risk),
                    "weather_risk": int(risk_res.weather_risk),
                    "weather_risk_label": risk_label(risk_res.weather_risk),
                    "load_adjusted_risk": int(risk_res.load_adjusted_risk),
                    "load_adjusted_risk_label": risk_label(risk_res.load_adjusted_risk),
                    "final_risk": int(risk_res.final_risk),
                    "final_risk_label": risk_label(risk_res.final_risk),
                    "risk_reason": risk_res.risk_reason,
                }
            )

        summary = summarize_route(
            total_distance_miles=route.distance_miles,
            total_travel_time_minutes=route.duration_minutes,
            checkpoints=cps,
            final_risks=final_risks,
        )
        summary_pairs.append((route.route_id, summary))

        # Keep leg summary metadata compact to avoid bloating API payloads
        compact_legs = [
            {
                "summary": leg.get("summary", ""),
                "distance_miles": round(float(leg.get("distance", 0.0)) / 1609.344, 2),
                "duration_minutes": round(float(leg.get("duration", 0.0)) / 60.0, 2),
            }
            for leg in route.legs
        ]

        analyzed_routes.append(
            {
                "route_id": route.route_id,
                "route_name": route.route_name,
                "distance_miles": route.distance_miles,
                "duration_minutes": route.duration_minutes,
                "geometry": route.geometry,
                "legs": compact_legs,
                "summary": {
                    "total_distance_miles": summary.total_distance_miles,
                    "total_travel_time_minutes": summary.total_travel_time_minutes,
                    "checkpoint_count": summary.checkpoint_count,
                    "miles_low": summary.miles_low,
                    "miles_moderate": summary.miles_moderate,
                    "miles_high": summary.miles_high,
                    "miles_severe": summary.miles_severe,
                    "miles_no_travel": summary.miles_no_travel,
                    "average_risk_score": summary.average_risk_score,
                    "max_risk": summary.max_risk,
                    "max_risk_label": risk_label(summary.max_risk),
                    "severe_checkpoint_count": summary.severe_checkpoint_count,
                    "no_travel_checkpoint_count": summary.no_travel_checkpoint_count,
                },
                "checkpoints": checkpoint_payloads,
            }
        )

    ranked = rank_route_summaries(summary_pairs)
    rank_by_id = {route_id: idx + 1 for idx, (route_id, _) in enumerate(ranked)}
    recommended_route_id = ranked[0][0]

    for route_obj in analyzed_routes:
        rid = route_obj["route_id"]
        route_obj["rank"] = rank_by_id[rid]
        route_obj["is_recommended"] = rid == recommended_route_id

    analyzed_routes.sort(key=lambda item: item["rank"])

    heatmap = build_corridor_heatmap(
        routes=raw_routes,
        checkpoints_by_route=checkpoints_by_route,
        forecasts=forecasts,
        departure_datetime=departure_utc,
        load_weight_lbs=load_weight_lbs,
    )

    fewer_notice = None
    if len(analyzed_routes) < 3:
        fewer_notice = (
            f"Mapbox Directions returned {len(analyzed_routes)} driving route "
            f"alternative(s) for this corridor (up to 3 requested)."
        )

    return {
        "request": {
            "origin": origin_loc.query,
            "destination": dest_loc.query,
            "origin_resolved": {
                "place_name": origin_loc.place_name,
                "latitude": origin_loc.latitude,
                "longitude": origin_loc.longitude,
            },
            "destination_resolved": {
                "place_name": dest_loc.place_name,
                "latitude": dest_loc.latitude,
                "longitude": dest_loc.longitude,
            },
            "departure_datetime": departure_utc.isoformat(),
            "load_weight_lbs": load_weight_lbs,
            "checkpoint_interval_miles": checkpoint_interval_miles,
        },
        "recommended_route_id": recommended_route_id,
        "recommendation_reason": RECOMMENDATION_EXPLANATION,
        "routes": analyzed_routes,
        "heatmap": heatmap,
        "metadata": {
            "routes_returned": len(analyzed_routes),
            "routes_requested": 3,
            "fewer_alternatives_notice": fewer_notice,
            "segment_attribution_method": "voronoi_midpoint",
            "weather_provider": "Open-Meteo",
            "routing_provider": "Mapbox Directions",
        },
    }
