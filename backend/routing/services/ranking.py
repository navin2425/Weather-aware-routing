from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from routing.services.checkpoints import RouteCheckpoint
from routing.services.risk import RiskLevel

RECOMMENDATION_EXPLANATION = (
    "Recommended because it has the fewest severe-risk miles, "
    "followed by fewer high-risk miles and lower average risk."
)


@dataclass(frozen=True)
class RouteRiskSummary:
    total_distance_miles: float
    total_travel_time_minutes: float
    checkpoint_count: int
    miles_low: float
    miles_moderate: float
    miles_high: float
    miles_severe: float
    miles_no_travel: float
    average_risk_score: float
    average_risk_score_exact: float
    max_risk: int
    severe_checkpoint_count: int
    no_travel_checkpoint_count: int


def summarize_route(
    total_distance_miles: float,
    total_travel_time_minutes: float,
    checkpoints: Sequence[RouteCheckpoint],
    final_risks: Sequence[RiskLevel | int],
) -> RouteRiskSummary:
    """
    Attribute route mileage to each checkpoint's surrounding Voronoi midpoint segment
    so segment miles sum cleanly to total_distance_miles.
    """
    count = len(checkpoints)
    if count == 0:
        return RouteRiskSummary(
            total_distance_miles=round(total_distance_miles, 2),
            total_travel_time_minutes=round(total_travel_time_minutes, 2),
            checkpoint_count=0,
            miles_low=0.0,
            miles_moderate=0.0,
            miles_high=0.0,
            miles_severe=0.0,
            miles_no_travel=0.0,
            average_risk_score=1.0,
            average_risk_score_exact=1.0,
            max_risk=1,
            severe_checkpoint_count=0,
            no_travel_checkpoint_count=0,
        )

    distances = [cp.distance_from_start_miles for cp in checkpoints]
    miles_by_level: dict[RiskLevel, float] = {
        RiskLevel.LOW: 0.0,
        RiskLevel.MODERATE: 0.0,
        RiskLevel.HIGH: 0.0,
        RiskLevel.SEVERE: 0.0,
        RiskLevel.NO_TRAVEL: 0.0,
    }

    for idx, risk_val in enumerate(final_risks):
        level = RiskLevel(risk_val)
        if count == 1:
            seg_miles = total_distance_miles
        elif idx == 0:
            seg_miles = (distances[0] + distances[1]) / 2.0
        elif idx == count - 1:
            seg_miles = max(0.0, total_distance_miles - ((distances[idx - 1] + distances[idx]) / 2.0))
        else:
            left_mid = (distances[idx - 1] + distances[idx]) / 2.0
            right_mid = (distances[idx] + distances[idx + 1]) / 2.0
            seg_miles = max(0.0, right_mid - left_mid)
        miles_by_level[level] += seg_miles

    risk_ints = [int(r) for r in final_risks]
    avg_exact = sum(risk_ints) / count
    severe_count = sum(1 for r in risk_ints if r == int(RiskLevel.SEVERE))
    no_travel_count = sum(1 for r in risk_ints if r == int(RiskLevel.NO_TRAVEL))

    return RouteRiskSummary(
        total_distance_miles=round(total_distance_miles, 2),
        total_travel_time_minutes=round(total_travel_time_minutes, 2),
        checkpoint_count=count,
        miles_low=round(miles_by_level[RiskLevel.LOW], 2),
        miles_moderate=round(miles_by_level[RiskLevel.MODERATE], 2),
        miles_high=round(miles_by_level[RiskLevel.HIGH], 2),
        miles_severe=round(miles_by_level[RiskLevel.SEVERE], 2),
        miles_no_travel=round(miles_by_level[RiskLevel.NO_TRAVEL], 2),
        average_risk_score=round(avg_exact, 2),
        average_risk_score_exact=avg_exact,
        max_risk=max(risk_ints),
        severe_checkpoint_count=severe_count,
        no_travel_checkpoint_count=no_travel_count,
    )


def route_rank_key(summary: RouteRiskSummary) -> tuple[float, float, float, float, float]:
    """
    Lexicographic ranking priority:
      1. Fewest No Travel miles (never recommend No Travel over travelable routes)
      2. Fewest Severe miles
      3. Fewest High miles
      4. Lowest average risk score
      5. Shortest travel time (final tie breaker)
    """
    return (
        summary.miles_no_travel,
        summary.miles_severe,
        summary.miles_high,
        summary.average_risk_score_exact,
        summary.total_travel_time_minutes,
    )


def rank_route_summaries(
    items: Sequence[tuple[str, RouteRiskSummary]],
) -> list[tuple[str, RouteRiskSummary]]:
    """Return `(route_id, summary)` pairs sorted from safest (rank 1) to riskiest."""
    return sorted(items, key=lambda pair: route_rank_key(pair[1]))
