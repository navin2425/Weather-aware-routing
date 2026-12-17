from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from routing.exceptions import AppAPIError
from routing.services.checkpoints import generate_checkpoints
from routing.services.directions import METERS_PER_MILE, RawRoute
from routing.services.weather import (
    HourlyWeatherForecast,
    cm_to_inches,
    kmh_to_mph,
    lookup_weather_at_eta,
    mm_to_inches,
)


def _sample_route() -> RawRoute:
    # Straight east-west line of ~50 miles using exact leg annotations
    return RawRoute(
        route_id="route-1",
        route_name="Route A (via I-80)",
        distance_miles=50.0,
        duration_minutes=60.0,
        geometry={
            "type": "LineString",
            "coordinates": [
                [-88.0, 41.0],
                [-87.5, 41.0],
                [-87.0, 41.0],
            ],
        },
        legs=[
            {
                "summary": "I-80",
                "annotation": {
                    "distance": [25.0 * METERS_PER_MILE, 25.0 * METERS_PER_MILE],
                    "duration": [1200.0, 2400.0],  # first half 20 min, second half 40 min
                },
            }
        ],
    )


class TestCheckpointAndEtaGeneration:
    def test_checkpoint_eta_uses_route_travel_time(self) -> None:
        departure = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        route = _sample_route()
        checkpoints = generate_checkpoints(route, departure, interval_miles=25)

        assert len(checkpoints) == 3
        assert checkpoints[0].is_origin is True
        assert checkpoints[0].distance_from_start_miles == 0.0
        assert checkpoints[0].estimated_arrival_time == departure

        # Midpoint at 25 mi should reflect the first leg segment's 20-minute duration
        assert checkpoints[1].distance_from_start_miles == 25.0
        assert checkpoints[1].elapsed_minutes == pytest.approx(20.0, abs=0.1)
        assert checkpoints[1].estimated_arrival_time == departure + timedelta(minutes=20)
        assert checkpoints[1].longitude == pytest.approx(-87.5, abs=0.01)

        # Destination at 50 mi should be 60 minutes after departure
        assert checkpoints[2].is_destination is True
        assert checkpoints[2].distance_from_start_miles == 50.0
        assert checkpoints[2].estimated_arrival_time == departure + timedelta(minutes=60)


class TestWeatherConversionsAndLookup:
    def test_unit_conversions(self) -> None:
        assert kmh_to_mph(100.0) == pytest.approx(62.1371, rel=1e-4)
        assert mm_to_inches(25.4) == pytest.approx(1.0, rel=1e-4)
        assert cm_to_inches(2.54) == pytest.approx(1.0, rel=1e-4)

    def test_lookup_uses_closest_eta_hour(self) -> None:
        base = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        forecast = HourlyWeatherForecast(
            times=(base, base + timedelta(hours=1), base + timedelta(hours=2)),
            wind_mph=(15.0, 32.0, 50.0),
            rain_in_hr=(0.0, 0.2, 0.8),
            snow_in_hr=(0.0, 0.0, 1.5),
        )
        obs = lookup_weather_at_eta(forecast, base + timedelta(minutes=70))
        assert obs.forecast_hour_utc == base + timedelta(hours=1)
        assert obs.wind_speed_mph == 32.0

    def test_out_of_range_eta_raises_clear_error(self) -> None:
        base = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        forecast = HourlyWeatherForecast(
            times=(base, base + timedelta(hours=1)),
            wind_mph=(10.0, 12.0),
            rain_in_hr=(0.0, 0.0),
            snow_in_hr=(0.0, 0.0),
        )
        with pytest.raises(AppAPIError) as exc_info:
            lookup_weather_at_eta(forecast, base + timedelta(days=5))
        assert exc_info.value.code == "FORECAST_OUT_OF_RANGE"
        assert "Weather forecast is not available for the selected departure date." in exc_info.value.message
