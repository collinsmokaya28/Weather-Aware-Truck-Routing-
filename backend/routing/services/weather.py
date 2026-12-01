from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib

from django.conf import settings
from django.core.cache import cache
import requests

BATCH_SIZE = 50
HOURLY_FIELDS = "wind_speed_10m,wind_gusts_10m,rain,snowfall,temperature_2m,weather_code"


class WeatherError(Exception):
    """Raised when the upstream weather forecast service fails."""


@dataclass(frozen=True)
class WeatherSnapshot:
    wind_mph: float
    wind_gusts_mph: float
    rain_in_hr: float
    snow_in_hr: float
    temperature_f: float
    weather_code: int


def _to_utc_naive(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _parse_open_meteo_time(iso_str: str) -> datetime:
    return datetime.strptime(iso_str, "%Y-%m-%dT%H:%M")


def _interpolate_series(times: list[datetime], values: list[float | None], target: datetime) -> float:
    """Linearly interpolate a scalar hourly weather series at target UTC datetime."""
    if not times or not values:
        return 0.0

    clean_vals = [float(v) if v is not None else 0.0 for v in values]
    if target <= times[0]:
        return clean_vals[0]
    if target >= times[-1]:
        return clean_vals[-1]

    for idx in range(len(times) - 1):
        t0, t1 = times[idx], times[idx + 1]
        if t0 <= target <= t1:
            span = (t1 - t0).total_seconds()
            alpha = 0.0 if span <= 0 else (target - t0).total_seconds() / span
            return clean_vals[idx] + alpha * (clean_vals[idx + 1] - clean_vals[idx])

    return clean_vals[-1]


def extract_weather_at_time(hourly_payload: dict, target_dt: datetime) -> WeatherSnapshot:
    """Extract interpolated weather conditions for an arbitrary UTC timestamp."""
    raw_times = hourly_payload.get("time", [])
    if not raw_times:
        return WeatherSnapshot(0.0, 0.0, 0.0, 0.0, 50.0, 0)

    times = [_parse_open_meteo_time(t) for t in raw_times]
    target = _to_utc_naive(target_dt)

    wind = _interpolate_series(times, hourly_payload.get("wind_speed_10m", []), target)
    gusts = _interpolate_series(times, hourly_payload.get("wind_gusts_10m", []), target)
    rain = _interpolate_series(times, hourly_payload.get("rain", []), target)
    snow = _interpolate_series(times, hourly_payload.get("snowfall", []), target)
    temp_f = _interpolate_series(times, hourly_payload.get("temperature_2m", []), target)

    codes = hourly_payload.get("weather_code", [])
    nearest_idx = min(
        range(len(times)),
        key=lambda i: abs((times[i] - target).total_seconds()),
    )
    code = int(codes[nearest_idx] or 0) if nearest_idx < len(codes) else 0

    return WeatherSnapshot(
        wind_mph=round(max(0.0, wind), 2),
        wind_gusts_mph=round(max(0.0, gusts), 2),
        rain_in_hr=round(max(0.0, rain), 3),
        snow_in_hr=round(max(0.0, snow), 3),
        temperature_f=round(temp_f, 1),
        weather_code=code,
    )


def _fetch_open_meteo_batch(coords: list[tuple[float, float]], forecast_days: int) -> list[dict]:
    url = f"{settings.OPEN_METEO_BASE_URL.rstrip('/')}/v1/forecast"
    lat_param = ",".join(f"{lat:.4f}" for lat, _ in coords)
    lng_param = ",".join(f"{lng:.4f}" for _, lng in coords)

    response = requests.get(
        url,
        params={
            "latitude": lat_param,
            "longitude": lng_param,
            "hourly": HOURLY_FIELDS,
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "temperature_unit": "fahrenheit",
            "timezone": "UTC",
            "forecast_days": forecast_days,
        },
        timeout=settings.HTTP_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    data = response.json()
    if isinstance(data, list):
        return [item.get("hourly", {}) for item in data]
    if isinstance(data, dict):
        return [data.get("hourly", {})]
    raise WeatherError("Unexpected weather response format.")


def fetch_hourly_forecasts_batch(
    coordinates: list[tuple[float, float]],
    forecast_days: int = 5,
) -> dict[tuple[float, float], dict]:
    """
    Fetch Open-Meteo hourly forecasts for a list of (lat, lng) coordinates.

    Coordinates are snapped to 0.05 degrees (~3.5 mi) for deduplication and
    short-term in-memory caching so repeated slider scrubs or nearby checkpoints
    avoid redundant upstream API traffic.
    """
    if not coordinates:
        return {}

    snapped_map: dict[tuple[float, float], tuple[float, float]] = {}
    missing: list[tuple[float, float]] = []
    results: dict[tuple[float, float], dict] = {}

    for lat, lng in coordinates:
        snapped = (round(round(lat * 20.0) / 20.0, 2), round(round(lng * 20.0) / 20.0, 2))
        snapped_map[(lat, lng)] = snapped
        if snapped in results:
            continue
        cache_key = f"meteo:{forecast_days}:{hashlib.md5(f'{snapped[0]},{snapped[1]}'.encode()).hexdigest()}"
        cached = cache.get(cache_key)
        if cached is not None:
            results[snapped] = cached
        elif snapped not in missing:
            missing.append(snapped)

    for start in range(0, len(missing), BATCH_SIZE):
        chunk = missing[start : start + BATCH_SIZE]
        try:
            hourly_list = _fetch_open_meteo_batch(chunk, forecast_days)
        except requests.RequestException as exc:
            raise WeatherError(f"Weather service unavailable: {exc}") from exc

        for coord, hourly in zip(chunk, hourly_list):
            results[coord] = hourly
            cache_key = f"meteo:{forecast_days}:{hashlib.md5(f'{coord[0]},{coord[1]}'.encode()).hexdigest()}"
            cache.set(cache_key, hourly, timeout=600)

    return {orig: results.get(snapped, {}) for orig, snapped in snapped_map.items()}
