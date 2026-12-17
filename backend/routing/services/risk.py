from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class RiskLevel(IntEnum):
    LOW = 1
    MODERATE = 2
    HIGH = 3
    SEVERE = 4
    NO_TRAVEL = 5


RISK_LABELS: dict[RiskLevel, str] = {
    RiskLevel.LOW: "Low",
    RiskLevel.MODERATE: "Moderate",
    RiskLevel.HIGH: "High",
    RiskLevel.SEVERE: "Severe",
    RiskLevel.NO_TRAVEL: "No Travel",
}


@dataclass(frozen=True)
class CheckpointRiskResult:
    wind_risk: RiskLevel
    rain_risk: RiskLevel
    snow_risk: RiskLevel
    weather_risk: RiskLevel
    load_adjusted_risk: RiskLevel
    final_risk: RiskLevel
    risk_reason: str


def risk_label(level: RiskLevel | int) -> str:
    return RISK_LABELS[RiskLevel(level)]


def classify_wind_risk(wind_mph: float) -> RiskLevel:
    """
    Deterministic wind thresholds (half-open intervals):
      < 25 mph      -> Low
      25–<35 mph    -> Moderate (25–34 mph)
      35–<45 mph    -> High (35–44 mph)
      45–<55 mph    -> Severe (45–54 mph)
      >= 55 mph     -> No Travel
    """
    if wind_mph >= 55.0:
        return RiskLevel.NO_TRAVEL
    if wind_mph >= 45.0:
        return RiskLevel.SEVERE
    if wind_mph >= 35.0:
        return RiskLevel.HIGH
    if wind_mph >= 25.0:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def classify_rain_risk(rain_in_hr: float) -> RiskLevel:
    """
    Deterministic rain thresholds:
      < 0.10 in/hr     -> Low
      0.10–0.25 in/hr  -> Moderate
      > 0.25–0.50      -> High
      > 0.50–1.00      -> Severe
      > 1.00           -> No Travel
    """
    if rain_in_hr > 1.00:
        return RiskLevel.NO_TRAVEL
    if rain_in_hr > 0.50:
        return RiskLevel.SEVERE
    if rain_in_hr > 0.25:
        return RiskLevel.HIGH
    if rain_in_hr >= 0.10:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def classify_snow_risk(snow_in_hr: float) -> RiskLevel:
    """
    Deterministic snow thresholds:
      < 0.5 in/hr    -> Low
      0.5–1.0 in/hr  -> Moderate
      > 1.0–2.0      -> High
      > 2.0–3.0      -> Severe
      > 3.0          -> No Travel
    """
    if snow_in_hr > 3.0:
        return RiskLevel.NO_TRAVEL
    if snow_in_hr > 2.0:
        return RiskLevel.SEVERE
    if snow_in_hr > 1.0:
        return RiskLevel.HIGH
    if snow_in_hr >= 0.5:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def _weather_driver_reason(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    wind_risk: RiskLevel,
    rain_risk: RiskLevel,
    snow_risk: RiskLevel,
    target_level: RiskLevel,
) -> str:
    if target_level == RiskLevel.LOW:
        return "Clear / Low weather risk"

    reasons: list[str] = []
    if wind_risk == target_level:
        if wind_mph >= 55.0:
            reasons.append("Wind >= 55 mph")
        elif wind_mph >= 45.0:
            reasons.append("Wind 45–54 mph")
        elif wind_mph >= 35.0:
            reasons.append("Wind 35–44 mph")
        elif wind_mph >= 25.0:
            reasons.append("Wind 25–34 mph")

    if rain_risk == target_level:
        if rain_in_hr > 1.00:
            reasons.append("Rain > 1.00 in/hr")
        elif rain_in_hr > 0.50:
            reasons.append("Rain > 0.50–1.00 in/hr")
        elif rain_in_hr > 0.25:
            reasons.append("Rain > 0.25–0.50 in/hr")
        elif rain_in_hr >= 0.10:
            reasons.append("Rain 0.10–0.25 in/hr")

    if snow_risk == target_level:
        if snow_in_hr > 3.0:
            reasons.append("Snow > 3.0 in/hr")
        elif snow_in_hr > 2.0:
            reasons.append("Snow > 2.0–3.0 in/hr")
        elif snow_in_hr > 1.0:
            reasons.append("Snow > 1.0–2.0 in/hr")
        elif snow_in_hr >= 0.5:
            reasons.append("Snow 0.5–1.0 in/hr")

    return "; ".join(reasons) if reasons else f"{risk_label(target_level)} weather conditions"


def apply_load_rules(
    wind_mph: float,
    weather_risk: RiskLevel,
    load_weight_lbs: float,
) -> tuple[RiskLevel, str | None]:
    """
    Apply truck load rules AFTER determining base weather severity:
      Rule 1: Wind >= 55 mph -> No Travel for any load
      Rule 2: Wind 45–54 mph AND load > 30,000 lb -> No Travel
      Rule 3: Wind 35–44 mph AND load > 40,000 lb -> Severe
    """
    if wind_mph >= 55.0:
        return RiskLevel.NO_TRAVEL, "Wind >= 55 mph"

    if 45.0 <= wind_mph < 55.0 and load_weight_lbs > 30000.0:
        return RiskLevel.NO_TRAVEL, "Wind 45–54 mph with load > 30,000 lb"

    if 35.0 <= wind_mph < 45.0 and load_weight_lbs > 40000.0:
        upgraded = max(weather_risk, RiskLevel.SEVERE)
        if weather_risk <= RiskLevel.SEVERE:
            return upgraded, "Wind 35–44 mph with load > 40,000 lb"
        return upgraded, None

    return weather_risk, None


def evaluate_checkpoint_risk(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    load_weight_lbs: float,
) -> CheckpointRiskResult:
    """Calculate base weather severity, load-adjusted severity, final risk, and exact rule reason."""
    wind_risk = classify_wind_risk(wind_mph)
    rain_risk = classify_rain_risk(rain_in_hr)
    snow_risk = classify_snow_risk(snow_in_hr)

    weather_risk = max(wind_risk, rain_risk, snow_risk)
    load_adjusted_risk, load_reason = apply_load_rules(
        wind_mph=wind_mph,
        weather_risk=weather_risk,
        load_weight_lbs=load_weight_lbs,
    )
    final_risk = max(weather_risk, load_adjusted_risk)

    if load_reason is not None and final_risk == load_adjusted_risk:
        risk_reason = load_reason
    else:
        risk_reason = _weather_driver_reason(
            wind_mph=wind_mph,
            rain_in_hr=rain_in_hr,
            snow_in_hr=snow_in_hr,
            wind_risk=wind_risk,
            rain_risk=rain_risk,
            snow_risk=snow_risk,
            target_level=final_risk,
        )

    return CheckpointRiskResult(
        wind_risk=wind_risk,
        rain_risk=rain_risk,
        snow_risk=snow_risk,
        weather_risk=weather_risk,
        load_adjusted_risk=load_adjusted_risk,
        final_risk=final_risk,
        risk_reason=risk_reason,
    )
