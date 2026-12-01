from dataclasses import dataclass
from datetime import datetime, timedelta
import math

EARTH_RADIUS_MILES = 3958.7613


@dataclass(frozen=True)
class RouteCheckpoint:
    index: int
    lat: float
    lng: float
    mile_marker: float
    segment_miles: float
    eta: datetime


def haversine_miles(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute great-circle distance in statute miles between two WGS84 points."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * (math.sin(d_lambda / 2.0) ** 2)
    )
    return 2.0 * EARTH_RADIUS_MILES * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def compute_cumulative_miles(coordinates_lng_lat: list[list[float]]) -> list[float]:
    """Return cumulative distance in miles along an ordered list of [lng, lat] coordinates."""
    if not coordinates_lng_lat:
        return []
    cumulative = [0.0]
    for idx in range(1, len(coordinates_lng_lat)):
        prev_lng, prev_lat = coordinates_lng_lat[idx - 1][:2]
        curr_lng, curr_lat = coordinates_lng_lat[idx][:2]
        cumulative.append(cumulative[-1] + haversine_miles(prev_lat, prev_lng, curr_lat, curr_lng))
    return cumulative


def _interpolate_coordinate(
    coordinates_lng_lat: list[list[float]],
    cumulative_miles: list[float],
    target_mile: float,
    start_hint: int = 0,
) -> tuple[float, float, int]:
    """Interpolate (lat, lng) at target_mile along the polyline using monotonic segment hints."""
    if target_mile <= 0.0:
        lng, lat = coordinates_lng_lat[0][:2]
        return lat, lng, 0

    total = cumulative_miles[-1]
    if target_mile >= total:
        lng, lat = coordinates_lng_lat[-1][:2]
        return lat, lng, len(coordinates_lng_lat) - 1

    idx = start_hint
    while idx < len(cumulative_miles) - 2 and cumulative_miles[idx + 1] < target_mile:
        idx += 1

    seg_start = cumulative_miles[idx]
    seg_end = cumulative_miles[idx + 1]
    seg_len = seg_end - seg_start
    t = 0.0 if seg_len <= 1e-9 else (target_mile - seg_start) / seg_len

    lng1, lat1 = coordinates_lng_lat[idx][:2]
    lng2, lat2 = coordinates_lng_lat[idx + 1][:2]
    lat = lat1 + t * (lat2 - lat1)
    lng = lng1 + t * (lng2 - lng1)
    return lat, lng, idx


def sample_route_checkpoints(
    coordinates_lng_lat: list[list[float]],
    duration_seconds: float,
    departure_dt: datetime,
    interval_miles: int,
) -> tuple[float, list[RouteCheckpoint]]:
    """
    Sample checkpoints every `interval_miles` (10 / 25 / 50) along a route polyline.

    Returns (total_miles, checkpoints) with proportional ETAs and Voronoi segment
    distances whose sum equals total_miles.
    """
    if interval_miles not in (10, 25, 50):
        raise ValueError("interval_miles must be one of 10, 25, or 50")
    if len(coordinates_lng_lat) < 2:
        raise ValueError("Route geometry must contain at least 2 coordinate pairs")

    cumulative = compute_cumulative_miles(coordinates_lng_lat)
    total_miles = cumulative[-1]

    markers: list[float] = [0.0]
    step = float(interval_miles)
    next_mile = step
    while next_mile < total_miles - 0.05:
        markers.append(next_mile)
        next_mile += step
    if total_miles > 0.05:
        markers.append(total_miles)

    checkpoints: list[RouteCheckpoint] = []
    hint = 0
    for i, marker in enumerate(markers):
        lat, lng, hint = _interpolate_coordinate(coordinates_lng_lat, cumulative, marker, hint)
        fraction = 0.0 if total_miles <= 1e-9 else marker / total_miles
        eta = departure_dt + timedelta(seconds=duration_seconds * fraction)

        if len(markers) == 1:
            seg_miles = total_miles
        elif i == 0:
            seg_miles = (markers[0] + markers[1]) / 2.0
        elif i == len(markers) - 1:
            seg_miles = total_miles - (markers[i - 1] + markers[i]) / 2.0
        else:
            seg_miles = (markers[i + 1] - markers[i - 1]) / 2.0

        checkpoints.append(
            RouteCheckpoint(
                index=i,
                lat=round(lat, 6),
                lng=round(lng, 6),
                mile_marker=round(marker, 2),
                segment_miles=round(seg_miles, 4),
                eta=eta,
            )
        )

    return round(total_miles, 2), checkpoints
