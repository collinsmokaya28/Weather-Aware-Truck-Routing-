from datetime import datetime, timedelta
import math

from routing.services.osrm import RawRoute
from routing.services.risk import assess_checkpoint_risk
from routing.services.weather import extract_weather_at_time

FORECAST_HOURS = 48


def build_corridor_grid_points(
    routes: list[RawRoute],
    spine_samples_per_route: int = 8,
) -> list[tuple[float, float]]:
    """
    Build a compact spatial grid straddling all 3 route corridors.

    For each sampled spine vertex, generates center and perpendicular flanking
    points (~18 miles off-axis) so the canvas heatmap renders a realistic weather
    swath across all alternative corridors without excessive API fan-out.
    """
    all_lats: list[float] = []
    all_lngs: list[float] = []
    for route in routes:
        for lng, lat in route.coordinates_lng_lat:
            all_lats.append(lat)
            all_lngs.append(lng)

    lat_span = max(all_lats) - min(all_lats)
    lng_span = max(all_lngs) - min(all_lngs)
    corridor_half_width = max(0.18, min(0.55, max(lat_span, lng_span) * 0.08))

    grid_points: list[tuple[float, float]] = []
    seen_buckets: set[tuple[float, float]] = set()

    def _add_point(lat: float, lng: float) -> None:
        clamped_lat = max(-85.0, min(85.0, lat))
        clamped_lng = max(-179.9, min(179.9, lng))
        bucket = (round(clamped_lat, 1), round(clamped_lng, 1))
        if bucket not in seen_buckets:
            seen_buckets.add(bucket)
            grid_points.append((round(clamped_lat, 4), round(clamped_lng, 4)))

    for route in routes:
        coords = route.coordinates_lng_lat
        n = len(coords)
        if n < 2:
            continue
        indices = sorted(
            {
                min(n - 1, int(round(i * (n - 1) / max(1, spine_samples_per_route - 1))))
                for i in range(spine_samples_per_route)
            }
        )
        for idx in indices:
            lng, lat = coords[idx][:2]
            _add_point(lat, lng)

            prev_idx = max(0, idx - 1)
            next_idx = min(n - 1, idx + 1)
            p_lng, p_lat = coords[prev_idx][:2]
            n_lng, n_lat = coords[next_idx][:2]
            dx = n_lng - p_lng
            dy = n_lat - p_lat
            norm = math.hypot(dx, dy)
            if norm > 1e-6:
                perp_lat = dx / norm
                perp_lng = -dy / norm
            else:
                perp_lat, perp_lng = 1.0, 0.0

            _add_point(lat + perp_lat * corridor_half_width, lng + perp_lng * corridor_half_width)
            _add_point(lat - perp_lat * corridor_half_width, lng - perp_lng * corridor_half_width)

    return grid_points[:42]


def build_heatmap_timeline(
    grid_points: list[tuple[float, float]],
    forecasts_by_coord: dict[tuple[float, float], dict],
    departure_dt: datetime,
    load_weight_lbs: float,
) -> list[dict]:
    """
    Build 0..48 hour forecast frames for the trip corridor heatmap slider.

    Each frame includes precomputed intensity values for combined risk, wind,
    rain, and snow so client-side scrubbing across all 49 hours is instantaneous.
    """
    frames: list[dict] = []
    for hour_offset in range(FORECAST_HOURS + 1):
        target_dt = departure_dt + timedelta(hours=hour_offset)
        points_payload: list[dict] = []
        max_risk_score = 0

        for coord in grid_points:
            hourly = forecasts_by_coord.get(coord, {})
            snap = extract_weather_at_time(hourly, target_dt)
            risk = assess_checkpoint_risk(
                wind_mph=snap.wind_mph,
                rain_in_hr=snap.rain_in_hr,
                snow_in_hr=snap.snow_in_hr,
                load_weight_lbs=load_weight_lbs,
            )
            score = int(risk.level)
            if score > max_risk_score:
                max_risk_score = score

            points_payload.append(
                {
                    "lat": coord[0],
                    "lng": coord[1],
                    "risk_score": score,
                    "risk_level": risk.level.label,
                    "wind_mph": snap.wind_mph,
                    "rain_in_hr": snap.rain_in_hr,
                    "snow_in_hr": snap.snow_in_hr,
                }
            )

        frames.append(
            {
                "hour_offset": hour_offset,
                "timestamp": target_dt.isoformat(),
                "max_risk_score": max_risk_score,
                "points": points_payload,
            }
        )

    return frames
