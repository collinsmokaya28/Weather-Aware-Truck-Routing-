from dataclasses import dataclass
from enum import IntEnum


class RiskLevel(IntEnum):
    """Ordered severity scale used for checkpoint classification and route comparison."""

    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        return {
            RiskLevel.LOW: "Low",
            RiskLevel.MODERATE: "Moderate",
            RiskLevel.HIGH: "High",
            RiskLevel.SEVERE: "Severe",
            RiskLevel.NO_TRAVEL: "No Travel",
        }[self]


@dataclass(frozen=True)
class CheckpointRiskAssessment:
    level: RiskLevel
    wind_base_level: RiskLevel
    wind_effective_level: RiskLevel
    rain_level: RiskLevel
    snow_level: RiskLevel
    load_rule_applied: str | None
    triggers: list[str]

    def to_dict(self) -> dict:
        return {
            "level": self.level.label,
            "score": int(self.level),
            "wind_base_level": self.wind_base_level.label,
            "wind_effective_level": self.wind_effective_level.label,
            "rain_level": self.rain_level.label,
            "snow_level": self.snow_level.label,
            "load_rule_applied": self.load_rule_applied,
            "triggers": self.triggers,
        }


def classify_wind_base(wind_mph: float) -> RiskLevel:
    """Classify sustained wind speed (mph) prior to load-weight adjustments."""
    speed = max(0.0, float(wind_mph))
    if speed < 25.0:
        return RiskLevel.LOW
    if speed < 35.0:
        return RiskLevel.MODERATE
    if speed < 45.0:
        return RiskLevel.HIGH
    if speed < 55.0:
        return RiskLevel.SEVERE
    return RiskLevel.NO_TRAVEL


def classify_rain(rain_in_hr: float) -> RiskLevel:
    """Classify rainfall rate (in/hr)."""
    rate = max(0.0, float(rain_in_hr))
    if rate < 0.10:
        return RiskLevel.LOW
    if rate < 0.25:
        return RiskLevel.MODERATE
    if rate < 0.50:
        return RiskLevel.HIGH
    if rate <= 1.00:
        return RiskLevel.SEVERE
    return RiskLevel.NO_TRAVEL


def classify_snow(snow_in_hr: float) -> RiskLevel:
    """Classify snowfall rate (in/hr)."""
    rate = max(0.0, float(snow_in_hr))
    if rate < 0.5:
        return RiskLevel.LOW
    if rate < 1.0:
        return RiskLevel.MODERATE
    if rate < 2.0:
        return RiskLevel.HIGH
    if rate <= 3.0:
        return RiskLevel.SEVERE
    return RiskLevel.NO_TRAVEL


def apply_load_rules(wind_mph: float, load_weight_lbs: float) -> tuple[RiskLevel, str | None]:
    """
    Evaluate wind speed combined with cargo weight (lbs).

    Load escalation rules:
    - >= 55 mph -> No Travel for any load
    - 45-54 mph + > 30,000 lb -> No Travel
    - 35-44 mph + > 40,000 lb -> Severe
    """
    speed = max(0.0, float(wind_mph))
    weight = max(0.0, float(load_weight_lbs))
    base_level = classify_wind_base(speed)

    if speed >= 55.0:
        return RiskLevel.NO_TRAVEL, "Wind >= 55 mph triggers No Travel for any load"
    if 45.0 <= speed < 55.0 and weight > 30000.0:
        return RiskLevel.NO_TRAVEL, "Wind 45-54 mph with load > 30,000 lb escalated to No Travel"
    if 35.0 <= speed < 45.0 and weight > 40000.0:
        return RiskLevel.SEVERE, "Wind 35-44 mph with load > 40,000 lb escalated to Severe"

    return base_level, None


def assess_checkpoint_risk(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    load_weight_lbs: float,
) -> CheckpointRiskAssessment:
    """Compute overall risk level and explanatory triggers for a single checkpoint."""
    wind_base = classify_wind_base(wind_mph)
    wind_effective, load_rule = apply_load_rules(wind_mph, load_weight_lbs)
    rain_level = classify_rain(rain_in_hr)
    snow_level = classify_snow(snow_in_hr)

    overall = max(wind_effective, rain_level, snow_level)

    triggers: list[str] = []
    if wind_effective > RiskLevel.LOW:
        triggers.append(f"Wind {wind_mph:.1f} mph ({wind_effective.label})")
    if rain_level > RiskLevel.LOW:
        triggers.append(f"Rain {rain_in_hr:.2f} in/hr ({rain_level.label})")
    if snow_level > RiskLevel.LOW:
        triggers.append(f"Snow {snow_in_hr:.2f} in/hr ({snow_level.label})")
    if load_rule:
        triggers.append(load_rule)
    if not triggers:
        triggers.append("Clear corridor conditions")

    return CheckpointRiskAssessment(
        level=overall,
        wind_base_level=wind_base,
        wind_effective_level=wind_effective,
        rain_level=rain_level,
        snow_level=snow_level,
        load_rule_applied=load_rule,
        triggers=triggers,
    )
