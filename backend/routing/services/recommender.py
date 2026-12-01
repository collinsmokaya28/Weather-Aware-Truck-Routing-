from dataclasses import dataclass

from routing.services.risk import RiskLevel


@dataclass(frozen=True)
class RouteRiskSummary:
    low_miles: float
    moderate_miles: float
    high_miles: float
    severe_miles: float
    no_travel_miles: float
    average_risk_score: float
    max_risk_level: RiskLevel
    is_passable: bool

    def to_dict(self) -> dict:
        return {
            "low_miles": self.low_miles,
            "moderate_miles": self.moderate_miles,
            "high_miles": self.high_miles,
            "severe_miles": self.severe_miles,
            "no_travel_miles": self.no_travel_miles,
            "average_risk_score": self.average_risk_score,
            "max_risk_level": self.max_risk_level.label,
            "is_passable": self.is_passable,
        }


def summarize_route_risk(checkpoints: list[dict], total_miles: float) -> RouteRiskSummary:
    """Aggregate distance-weighted risk miles and mean risk score across checkpoints."""
    buckets = {
        RiskLevel.LOW: 0.0,
        RiskLevel.MODERATE: 0.0,
        RiskLevel.HIGH: 0.0,
        RiskLevel.SEVERE: 0.0,
        RiskLevel.NO_TRAVEL: 0.0,
    }
    weighted_sum = 0.0
    measured_miles = 0.0
    max_level = RiskLevel.LOW

    for cp in checkpoints:
        seg = float(cp["segment_miles"])
        score = int(cp["risk"]["score"])
        level = RiskLevel(score)
        buckets[level] += seg
        weighted_sum += score * seg
        measured_miles += seg
        if level > max_level:
            max_level = level

    denom = measured_miles if measured_miles > 0 else max(total_miles, 1.0)
    avg_score = round(weighted_sum / denom, 3)

    return RouteRiskSummary(
        low_miles=round(buckets[RiskLevel.LOW], 2),
        moderate_miles=round(buckets[RiskLevel.MODERATE], 2),
        high_miles=round(buckets[RiskLevel.HIGH], 2),
        severe_miles=round(buckets[RiskLevel.SEVERE], 2),
        no_travel_miles=round(buckets[RiskLevel.NO_TRAVEL], 2),
        average_risk_score=avg_score,
        max_risk_level=max_level,
        is_passable=buckets[RiskLevel.NO_TRAVEL] == 0.0,
    )


def route_sort_key(route: dict) -> tuple[float, float, float, float, float]:
    """
    Rank routes strictly by safety and travel efficiency:
    0. Avoid No Travel miles (impassable segments)
    1. Fewest Severe miles
    2. Fewest High miles
    3. Lowest average risk score
    4. Shortest travel time
    """
    summary = route["summary"]
    return (
        float(summary["no_travel_miles"]),
        float(summary["severe_miles"]),
        float(summary["high_miles"]),
        float(summary["average_risk_score"]),
        float(route["duration_minutes"]),
    )


def _format_duration(minutes: float) -> str:
    total = int(round(minutes))
    hours, mins = divmod(total, 60)
    return f"{hours}h {mins:02d}m" if hours else f"{mins}m"


def _build_reason(best: dict, others: list[dict]) -> str:
    s = best["summary"]
    if s["no_travel_miles"] > 0:
        return (
            f"All 3 corridors encounter No Travel conditions; {best['name']} minimizes "
            f"impassable exposure ({s['no_travel_miles']:.1f} mi) and Severe miles ({s['severe_miles']:.1f} mi)."
        )

    if not others:
        return "Recommended as the primary evaluated corridor."

    other_no_travel = [o for o in others if o["summary"]["no_travel_miles"] > 0]
    if len(other_no_travel) == len(others):
        return (
            f"Only fully passable corridor (0.0 No Travel mi); avoids impassable segments "
            f"on {', '.join(o['name'] for o in other_no_travel)}."
        )

    max_other_severe = max(o["summary"]["severe_miles"] for o in others)
    if s["severe_miles"] < max_other_severe:
        return (
            f"Fewest Severe miles ({s['severe_miles']:.1f} mi vs up to {max_other_severe:.1f} mi), "
            f"{s['high_miles']:.1f} High mi, avg risk {s['average_risk_score']:.2f}."
        )

    max_other_high = max(o["summary"]["high_miles"] for o in others)
    if s["high_miles"] < max_other_high:
        return (
            f"Tied on Severe miles ({s['severe_miles']:.1f} mi) with fewest High-risk miles "
            f"({s['high_miles']:.1f} mi vs up to {max_other_high:.1f} mi)."
        )

    max_other_avg = max(o["summary"]["average_risk_score"] for o in others)
    if s["average_risk_score"] < max_other_avg:
        return (
            f"Lowest average corridor risk ({s['average_risk_score']:.2f} vs up to "
            f"{max_other_avg:.2f}) with {_format_duration(best['duration_minutes'])} ETA."
        )

    return (
        f"Shortest travel time ({_format_duration(best['duration_minutes'])}) at "
        f"matched lowest risk ({s['average_risk_score']:.2f})."
    )


def rank_and_recommend_routes(routes: list[dict]) -> tuple[list[dict], dict]:
    """Annotate routes with ranks, mark the best route, and return recommendation metadata."""
    ordered = sorted(routes, key=route_sort_key)
    best_id = ordered[0]["route_id"]
    others = [r for r in ordered[1:]]
    reason = _build_reason(ordered[0], others)

    rank_lookup = {r["route_id"]: idx + 1 for idx, r in enumerate(ordered)}
    for route in routes:
        route["rank"] = rank_lookup[route["route_id"]]
        route["is_recommended"] = route["route_id"] == best_id

    recommendation = {
        "recommended_route_id": best_id,
        "recommended_route_name": ordered[0]["name"],
        "reason": reason,
        "criteria_priority": [
            "Avoid No Travel segments",
            "Fewest Severe miles",
            "Fewest High miles",
            "Lowest average risk",
            "Shortest travel time",
        ],
    }
    return routes, recommendation
