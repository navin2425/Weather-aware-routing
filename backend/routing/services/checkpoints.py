from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from routing.services.directions import METERS_PER_MILE, RawRoute

EARTH_RADIUS_MILES = 3958.7613


@dataclass(frozen=True)
class RouteCheckpoint:
    checkpoint_id: str
    route_id: str
    sequence: int
    is_origin: bool
    is_destination: bool
    distance_from_start_miles: float
    elapsed_minutes: float
    latitude: float
    longitude: float
    estimated_arrival_time: datetime


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in statute miles between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * (math.sin(d_lambda / 2.0) ** 2)
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_MILES * c


def _extract_cumulative_profile(
    coords: list[list[float]],
    route: RawRoute,
) -> tuple[list[float], list[float]]:
    """
    Build cumulative distance (miles) and cumulative duration (seconds) arrays
    aligned 1:1 with route geometry coordinates.
    """
    n_segments = len(coords) - 1
    leg_distances_m: list[float] = []
    leg_durations_s: list[float] = []

    for leg in route.legs:
        annotation = leg.get("annotation") if isinstance(leg, dict) else None
        if isinstance(annotation, dict):
            dists = annotation.get("distance")
            durs = annotation.get("duration")
            if isinstance(dists, list) and isinstance(durs, list) and len(dists) == len(durs):
                leg_distances_m.extend(float(d) for d in dists)
                leg_durations_s.extend(float(t) for t in durs)

    total_target_miles = max(route.distance_miles, 0.0)
    total_target_seconds = max(route.duration_minutes * 60.0, 0.0)

    if len(leg_distances_m) == n_segments and len(leg_durations_s) == n_segments:
        raw_total_miles = sum(leg_distances_m) / METERS_PER_MILE
        raw_total_seconds = sum(leg_durations_s)
        dist_scale = (total_target_miles / raw_total_miles) if raw_total_miles > 0 else 1.0
        time_scale = (total_target_seconds / raw_total_seconds) if raw_total_seconds > 0 else 1.0

        cum_miles = [0.0]
        cum_seconds = [0.0]
        for seg_m, seg_s in zip(leg_distances_m, leg_durations_s):
            cum_miles.append(cum_miles[-1] + (seg_m / METERS_PER_MILE) * dist_scale)
            cum_seconds.append(cum_seconds[-1] + seg_s * time_scale)
        return cum_miles, cum_seconds

    # Fallback: Haversine along geometry coordinates with proportional travel duration
    seg_miles = [
        haversine_miles(coords[i][1], coords[i][0], coords[i + 1][1], coords[i + 1][0])
        for i in range(n_segments)
    ]
    raw_total = sum(seg_miles)
    dist_scale = (total_target_miles / raw_total) if raw_total > 0 else 1.0

    cum_miles = [0.0]
    cum_seconds = [0.0]
    for sm in seg_miles:
        scaled_m = sm * dist_scale
        cum_miles.append(cum_miles[-1] + scaled_m)
        if total_target_miles > 0:
            cum_seconds.append(cum_seconds[-1] + total_target_seconds * (scaled_m / total_target_miles))
        else:
            cum_seconds.append(0.0)

    return cum_miles, cum_seconds


def _interpolate_along_profile(
    target_mile: float,
    coords: list[list[float]],
    cum_miles: list[float],
    cum_seconds: list[float],
) -> tuple[float, float, float]:
    """Return (latitude, longitude, elapsed_seconds) at target_mile along geometry."""
    if target_mile <= 0.0 or len(coords) == 1:
        return float(coords[0][1]), float(coords[0][0]), 0.0

    total_miles = cum_miles[-1]
    if target_mile >= total_miles:
        return float(coords[-1][1]), float(coords[-1][0]), float(cum_seconds[-1])

    # Binary search for segment containing target_mile
    lo, hi = 0, len(cum_miles) - 2
    while lo < hi:
        mid = (lo + hi) // 2
        if cum_miles[mid + 1] < target_mile:
            lo = mid + 1
        else:
            hi = mid

    seg_start_m = cum_miles[lo]
    seg_end_m = cum_miles[lo + 1]
    seg_len = seg_end_m - seg_start_m
    ratio = ((target_mile - seg_start_m) / seg_len) if seg_len > 0 else 0.0
    ratio = max(0.0, min(1.0, ratio))

    lon1, lat1 = float(coords[lo][0]), float(coords[lo][1])
    lon2, lat2 = float(coords[lo + 1][0]), float(coords[lo + 1][1])
    lat = lat1 + (lat2 - lat1) * ratio
    lon = lon1 + (lon2 - lon1) * ratio

    t1, t2 = cum_seconds[lo], cum_seconds[lo + 1]
    elapsed_seconds = t1 + (t2 - t1) * ratio
    return lat, lon, elapsed_seconds


def sample_corridor_points(
    route: RawRoute,
    step_miles: float = 8.0,
) -> list[tuple[float, float, float]]:
    """
    Sample (distance_miles, lat, lon) points along a route geometry for smooth
    heatmap interpolation without making extra weather API requests.
    """
    coords: list[list[float]] = route.geometry["coordinates"]
    cum_miles, cum_seconds = _extract_cumulative_profile(coords, route)
    total_miles = cum_miles[-1]
    if total_miles <= 0:
        return [(0.0, float(coords[0][1]), float(coords[0][0]))]

    targets: list[float] = [0.0]
    cursor = step_miles
    while cursor < total_miles - 0.5:
        targets.append(cursor)
        cursor += step_miles
    targets.append(total_miles)

    points: list[tuple[float, float, float]] = []
    for target in targets:
        lat, lon, _ = _interpolate_along_profile(target, coords, cum_miles, cum_seconds)
        points.append((round(target, 2), lat, lon))
    return points


def generate_checkpoints(
    route: RawRoute,
    departure_datetime: datetime,
    interval_miles: int,
) -> list[RouteCheckpoint]:
    """
    Generate checkpoints along the actual route geometry at approximately
    `interval_miles`, always including origin and destination.
    """
    coords: list[list[float]] = route.geometry["coordinates"]
    cum_miles, cum_seconds = _extract_cumulative_profile(coords, route)
    total_miles = cum_miles[-1]

    targets: list[float] = [0.0]
    if total_miles > interval_miles:
        cursor = float(interval_miles)
        min_tail_gap = min(1.5, interval_miles * 0.1)
        while cursor < total_miles - min_tail_gap:
            targets.append(cursor)
            cursor += float(interval_miles)
    if total_miles > 0.0:
        targets.append(total_miles)

    checkpoints: list[RouteCheckpoint] = []
    last_idx = len(targets) - 1
    for idx, target_mile in enumerate(targets):
        lat, lon, elapsed_seconds = _interpolate_along_profile(
            target_mile, coords, cum_miles, cum_seconds
        )
        eta = departure_datetime + timedelta(seconds=elapsed_seconds)
        checkpoints.append(
            RouteCheckpoint(
                checkpoint_id=f"{route.route_id}-cp-{idx}",
                route_id=route.route_id,
                sequence=idx,
                is_origin=(idx == 0),
                is_destination=(idx == last_idx),
                distance_from_start_miles=round(target_mile, 2),
                elapsed_minutes=round(elapsed_seconds / 60.0, 2),
                latitude=round(lat, 6),
                longitude=round(lon, 6),
                estimated_arrival_time=eta,
            )
        )
    return checkpoints
