from __future__ import annotations

from datetime import datetime, timezone

import pytest

from routing.services.checkpoints import RouteCheckpoint
from routing.services.ranking import rank_route_summaries, summarize_route
from routing.services.risk import (
    RiskLevel,
    classify_rain_risk,
    classify_snow_risk,
    classify_wind_risk,
    evaluate_checkpoint_risk,
)


def _cp(idx: int, dist: float) -> RouteCheckpoint:
    return RouteCheckpoint(
        checkpoint_id=f"r-cp-{idx}",
        route_id="r",
        sequence=idx,
        is_origin=(idx == 0),
        is_destination=False,
        distance_from_start_miles=dist,
        elapsed_minutes=dist,
        latitude=41.0,
        longitude=-88.0,
        estimated_arrival_time=datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc),
    )


class TestWindThresholds:
    @pytest.mark.parametrize(
        ("wind_mph", "expected"),
        [
            (0.0, RiskLevel.LOW),
            (24.99, RiskLevel.LOW),
            (25.0, RiskLevel.MODERATE),
            (30.0, RiskLevel.MODERATE),
            (34.99, RiskLevel.MODERATE),
            (35.0, RiskLevel.HIGH),
            (40.0, RiskLevel.HIGH),
            (44.99, RiskLevel.HIGH),
            (45.0, RiskLevel.SEVERE),
            (50.0, RiskLevel.SEVERE),
            (54.99, RiskLevel.SEVERE),
            (55.0, RiskLevel.NO_TRAVEL),
            (72.0, RiskLevel.NO_TRAVEL),
        ],
    )
    def test_wind_classification(self, wind_mph: float, expected: RiskLevel) -> None:
        assert classify_wind_risk(wind_mph) == expected


class TestRainThresholds:
    @pytest.mark.parametrize(
        ("rain_in", "expected"),
        [
            (0.0, RiskLevel.LOW),
            (0.09, RiskLevel.LOW),
            (0.10, RiskLevel.MODERATE),
            (0.25, RiskLevel.MODERATE),
            (0.26, RiskLevel.HIGH),
            (0.50, RiskLevel.HIGH),
            (0.51, RiskLevel.SEVERE),
            (1.00, RiskLevel.SEVERE),
            (1.01, RiskLevel.NO_TRAVEL),
        ],
    )
    def test_rain_classification(self, rain_in: float, expected: RiskLevel) -> None:
        assert classify_rain_risk(rain_in) == expected


class TestSnowThresholds:
    @pytest.mark.parametrize(
        ("snow_in", "expected"),
        [
            (0.0, RiskLevel.LOW),
            (0.49, RiskLevel.LOW),
            (0.50, RiskLevel.MODERATE),
            (1.00, RiskLevel.MODERATE),
            (1.01, RiskLevel.HIGH),
            (2.00, RiskLevel.HIGH),
            (2.01, RiskLevel.SEVERE),
            (3.00, RiskLevel.SEVERE),
            (3.01, RiskLevel.NO_TRAVEL),
        ],
    )
    def test_snow_classification(self, snow_in: float, expected: RiskLevel) -> None:
        assert classify_snow_risk(snow_in) == expected


class TestLoadRulesAndCombinedRisk:
    def test_combined_weather_uses_maximum_severity(self) -> None:
        # Wind High (40 mph), Rain Moderate (0.20 in/hr), Snow Low (0.1 in/hr) -> High
        result = evaluate_checkpoint_risk(
            wind_mph=40.0,
            rain_in_hr=0.20,
            snow_in_hr=0.10,
            load_weight_lbs=20000.0,
        )
        assert result.wind_risk == RiskLevel.HIGH
        assert result.rain_risk == RiskLevel.MODERATE
        assert result.snow_risk == RiskLevel.LOW
        assert result.weather_risk == RiskLevel.HIGH
        assert result.final_risk == RiskLevel.HIGH

    def test_wind_55_plus_no_travel_regardless_of_load(self) -> None:
        for load in (0.0, 15000.0, 45000.0):
            res = evaluate_checkpoint_risk(
                wind_mph=55.0,
                rain_in_hr=0.0,
                snow_in_hr=0.0,
                load_weight_lbs=load,
            )
            assert res.final_risk == RiskLevel.NO_TRAVEL
            assert res.risk_reason == "Wind >= 55 mph"

    def test_wind_45_to_54_with_load_over_30000_is_no_travel(self) -> None:
        heavy = evaluate_checkpoint_risk(
            wind_mph=48.0,
            rain_in_hr=0.0,
            snow_in_hr=0.0,
            load_weight_lbs=30001.0,
        )
        assert heavy.weather_risk == RiskLevel.SEVERE
        assert heavy.load_adjusted_risk == RiskLevel.NO_TRAVEL
        assert heavy.final_risk == RiskLevel.NO_TRAVEL
        assert "30,000" in heavy.risk_reason

        light = evaluate_checkpoint_risk(
            wind_mph=48.0,
            rain_in_hr=0.0,
            snow_in_hr=0.0,
            load_weight_lbs=30000.0,
        )
        assert light.final_risk == RiskLevel.SEVERE

    def test_wind_35_to_44_with_load_over_40000_is_severe(self) -> None:
        heavy = evaluate_checkpoint_risk(
            wind_mph=38.0,
            rain_in_hr=0.0,
            snow_in_hr=0.0,
            load_weight_lbs=40001.0,
        )
        assert heavy.weather_risk == RiskLevel.HIGH
        assert heavy.load_adjusted_risk == RiskLevel.SEVERE
        assert heavy.final_risk == RiskLevel.SEVERE
        assert "40,000" in heavy.risk_reason

        lighter = evaluate_checkpoint_risk(
            wind_mph=38.0,
            rain_in_hr=0.0,
            snow_in_hr=0.0,
            load_weight_lbs=40000.0,
        )
        assert lighter.final_risk == RiskLevel.HIGH


class TestRouteSummaryAndRanking:
    def test_segment_attribution_sums_to_total_distance(self) -> None:
        cps = [_cp(0, 0.0), _cp(1, 25.0), _cp(2, 50.0), _cp(3, 60.0)]
        risks = [RiskLevel.LOW, RiskLevel.MODERATE, RiskLevel.HIGH, RiskLevel.SEVERE]
        summary = summarize_route(60.0, 65.0, cps, risks)
        total_segmented = (
            summary.miles_low
            + summary.miles_moderate
            + summary.miles_high
            + summary.miles_severe
            + summary.miles_no_travel
        )
        assert total_segmented == pytest.approx(60.0)
        assert summary.severe_checkpoint_count == 1
        assert summary.max_risk == int(RiskLevel.SEVERE)

    def test_ranking_by_severe_miles(self) -> None:
        cps = [_cp(0, 0.0), _cp(1, 50.0), _cp(2, 100.0)]
        r1 = summarize_route(100.0, 120.0, cps, [RiskLevel.LOW, RiskLevel.SEVERE, RiskLevel.LOW])
        r2 = summarize_route(100.0, 90.0, cps, [RiskLevel.SEVERE, RiskLevel.SEVERE, RiskLevel.LOW])
        ranked = rank_route_summaries([("route-b", r2), ("route-a", r1)])
        assert [rid for rid, _ in ranked] == ["route-a", "route-b"]

    def test_ranking_by_high_miles_when_severe_tied(self) -> None:
        cps = [_cp(0, 0.0), _cp(1, 50.0), _cp(2, 100.0)]
        r_fewer_high = summarize_route(100.0, 130.0, cps, [RiskLevel.LOW, RiskLevel.HIGH, RiskLevel.LOW])
        r_more_high = summarize_route(100.0, 100.0, cps, [RiskLevel.HIGH, RiskLevel.HIGH, RiskLevel.LOW])
        ranked = rank_route_summaries([("more-high", r_more_high), ("fewer-high", r_fewer_high)])
        assert [rid for rid, _ in ranked] == ["fewer-high", "more-high"]

    def test_ranking_by_average_risk_when_severe_and_high_tied(self) -> None:
        cps = [_cp(0, 0.0), _cp(1, 50.0), _cp(2, 100.0)]
        r_low_avg = summarize_route(100.0, 130.0, cps, [RiskLevel.LOW, RiskLevel.LOW, RiskLevel.LOW])
        r_mod_avg = summarize_route(100.0, 100.0, cps, [RiskLevel.MODERATE, RiskLevel.MODERATE, RiskLevel.LOW])
        ranked = rank_route_summaries([("mod", r_mod_avg), ("low", r_low_avg)])
        assert [rid for rid, _ in ranked] == ["low", "mod"]

    def test_ranking_tie_breaker_shortest_travel_time(self) -> None:
        cps = [_cp(0, 0.0), _cp(1, 50.0), _cp(2, 100.0)]
        r_slower = summarize_route(100.0, 125.0, cps, [RiskLevel.LOW, RiskLevel.LOW, RiskLevel.LOW])
        r_faster = summarize_route(100.0, 110.0, cps, [RiskLevel.LOW, RiskLevel.LOW, RiskLevel.LOW])
        ranked = rank_route_summaries([("slower", r_slower), ("faster", r_faster)])
        assert [rid for rid, _ in ranked] == ["faster", "slower"]
