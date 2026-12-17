from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from routing.services.directions import METERS_PER_MILE, RawRoute
from routing.services.geocoding import GeocodedLocation
from routing.services.weather import HourlyWeatherForecast


@pytest.fixture(autouse=True)
def clear_cache() -> None:
    cache.clear()


def _build_mock_forecast(start_utc: datetime, hours: int = 72) -> HourlyWeatherForecast:
    times = tuple(start_utc + timedelta(hours=h) for h in range(hours))
    return HourlyWeatherForecast(
        times=times,
        wind_mph=tuple(18.0 for _ in range(hours)),
        rain_in_hr=tuple(0.0 for _ in range(hours)),
        snow_in_hr=tuple(0.0 for _ in range(hours)),
    )


class TestRoutingApiEndpoints:
    def test_health_endpoint(self) -> None:
        client = APIClient()
        resp = client.get("/api/health/")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}

    def test_validation_rejects_negative_load_and_invalid_interval(self) -> None:
        client = APIClient()
        resp = client.post(
            "/api/routes/analyze/",
            data={
                "origin": "Chicago, IL",
                "destination": "Des Moines, IA",
                "departure_datetime": "2026-12-16T10:00:00Z",
                "load_weight_lbs": -500,
                "checkpoint_interval_miles": 15,
            },
            format="json",
        )
        assert resp.status_code == 400
        body = resp.json()
        assert body["error"]["code"] == "VALIDATION_ERROR"

    @patch("routing.services.analyze.fetch_forecasts_for_points")
    @patch("routing.services.analyze.fetch_driving_routes")
    @patch("routing.services.analyze.geocode_place")
    def test_analyze_routes_ranks_and_returns_heatmap(
        self,
        mock_geocode,
        mock_directions,
        mock_weather,
    ) -> None:
        departure = (datetime.now(timezone.utc) + timedelta(hours=6)).replace(
            minute=0, second=0, microsecond=0
        )

        mock_geocode.side_effect = [
            GeocodedLocation("Chicago, IL", "Chicago, Illinois", 41.8781, -87.6298),
            GeocodedLocation("Des Moines, IA", "Des Moines, Iowa", 41.5868, -93.6250),
        ]

        route_a = RawRoute(
            route_id="route-1",
            route_name="Route A (via I-80 W)",
            distance_miles=50.0,
            duration_minutes=60.0,
            geometry={
                "type": "LineString",
                "coordinates": [[-87.62, 41.88], [-88.20, 41.70]],
            },
            legs=[{"summary": "I-80 W", "distance": 50 * METERS_PER_MILE, "duration": 3600}],
        )
        route_b = RawRoute(
            route_id="route-2",
            route_name="Route B (via US-30 W)",
            distance_miles=60.0,
            duration_minutes=70.0,
            geometry={
                "type": "LineString",
                "coordinates": [[-87.62, 41.88], [-88.35, 41.95]],
            },
            legs=[{"summary": "US-30 W", "distance": 60 * METERS_PER_MILE, "duration": 4200}],
        )
        mock_directions.return_value = [route_a, route_b]

        calm_forecast = _build_mock_forecast(departure)
        windy_forecast = HourlyWeatherForecast(
            times=calm_forecast.times,
            wind_mph=tuple(48.0 for _ in calm_forecast.times),
            rain_in_hr=calm_forecast.rain_in_hr,
            snow_in_hr=calm_forecast.snow_in_hr,
        )

        # Make route-1's destination grid windy (Severe/No Travel) and route-2 calm
        def fake_forecasts(points):
            out = {}
            for lat, lon in points:
                grid = (round(lat, 2), round(lon, 2))
                out[grid] = windy_forecast if lon > -88.25 and lat < 41.75 else calm_forecast
            return out

        mock_weather.side_effect = fake_forecasts

        client = APIClient()
        resp = client.post(
            "/api/routes/analyze/",
            data={
                "origin": "Chicago, IL",
                "destination": "Des Moines, IA",
                "departure_datetime": departure.isoformat(),
                "load_weight_lbs": 35000,
                "checkpoint_interval_miles": 25,
            },
            format="json",
        )
        assert resp.status_code == 200
        payload = resp.json()

        # Route B (calm) must beat Route A (48 mph wind + 35k lb load -> No Travel)
        assert payload["recommended_route_id"] == "route-2"
        assert payload["routes"][0]["route_id"] == "route-2"
        assert payload["routes"][0]["is_recommended"] is True
        assert payload["metadata"]["routes_returned"] == 2
        assert payload["metadata"]["fewer_alternatives_notice"] is not None
        assert payload["heatmap"]["available_hours"] == 49
        assert payload["heatmap"]["label"] == "Forecast weather risk corridor"
