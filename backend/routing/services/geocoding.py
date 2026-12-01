from dataclasses import dataclass
import hashlib
import re

from django.conf import settings
from django.core.cache import cache
import requests

COORDINATE_PATTERN = re.compile(
    r"^\s*(-?\d+(?:\.\d+)?)\s*[,;\s]\s*(-?\d+(?:\.\d+)?)\s*$"
)

USER_AGENT = "WeatherAwareTruckRouting/1.0 (https://github.com/collinsmokaya28/Weather-Aware-Truck-Routing-)"


class GeocodingError(Exception):
    """Raised when an origin or destination cannot be resolved to coordinates."""


@dataclass(frozen=True)
class GeoPoint:
    lat: float
    lng: float
    display_name: str

    def to_dict(self) -> dict:
        return {
            "lat": self.lat,
            "lng": self.lng,
            "display_name": self.display_name,
        }


def _cache_key(prefix: str, query: str) -> str:
    digest = hashlib.sha256(query.strip().lower().encode("utf-8")).hexdigest()[:24]
    return f"{prefix}:{digest}"


def parse_direct_coordinates(text: str) -> GeoPoint | None:
    """Parse raw 'lat, lng' strings directly without calling an external API."""
    match = COORDINATE_PATTERN.match(text or "")
    if not match:
        return None
    lat = float(match.group(1))
    lng = float(match.group(2))
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
        raise GeocodingError(f"Coordinates out of WGS84 bounds: {lat}, {lng}")
    return GeoPoint(lat=round(lat, 6), lng=round(lng, 6), display_name=f"{lat:.4f}, {lng:.4f}")


def _search_nominatim(query: str, limit: int) -> list[GeoPoint]:
    url = f"{settings.NOMINATIM_BASE_URL.rstrip('/')}/search"
    response = requests.get(
        url,
        params={
            "q": query,
            "format": "jsonv2",
            "limit": limit,
            "addressdetails": 1,
        },
        headers={"User-Agent": USER_AGENT, "Accept-Language": "en"},
        timeout=settings.HTTP_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    rows = response.json()
    return [
        GeoPoint(
            lat=round(float(item["lat"]), 6),
            lng=round(float(item["lon"]), 6),
            display_name=item.get("display_name") or query,
        )
        for item in rows
        if "lat" in item and "lon" in item
    ]


def _search_photon(query: str, limit: int) -> list[GeoPoint]:
    """Fallback OpenStreetMap geocoder when Nominatim rate-limits shared cloud IPs."""
    response = requests.get(
        "https://photon.komoot.io/api/",
        params={"q": query, "limit": limit, "lang": "en"},
        headers={"User-Agent": USER_AGENT},
        timeout=settings.HTTP_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    features = response.json().get("features", [])
    results: list[GeoPoint] = []
    for feat in features:
        coords = feat.get("geometry", {}).get("coordinates", [])
        props = feat.get("properties", {})
        if len(coords) < 2:
            continue
        label_parts = [
            props.get("name"),
            props.get("city") or props.get("county"),
            props.get("state"),
            props.get("country"),
        ]
        deduped_parts = []
        for part in label_parts:
            if part and part not in deduped_parts:
                deduped_parts.append(part)
        results.append(
            GeoPoint(
                lat=round(float(coords[1]), 6),
                lng=round(float(coords[0]), 6),
                display_name=", ".join(deduped_parts) or query,
            )
        )
    return results


def search_places(query: str, limit: int = 5) -> list[GeoPoint]:
    """Return geocoding suggestions for a location query, cached for 30 minutes."""
    cleaned = (query or "").strip()
    if len(cleaned) < 2:
        return []

    direct = parse_direct_coordinates(cleaned)
    if direct is not None:
        return [direct]

    key = _cache_key(f"geocode_search_{limit}", cleaned)
    cached = cache.get(key)
    if cached is not None:
        return cached

    results: list[GeoPoint] = []
    try:
        results = _search_nominatim(cleaned, limit)
    except requests.RequestException:
        results = []

    if not results:
        try:
            results = _search_photon(cleaned, limit)
        except requests.RequestException:
            results = []

    if results:
        cache.set(key, results, timeout=1800)
    return results


def geocode_location(query: str) -> GeoPoint:
    """Resolve an address, city, or coordinate string into a single GeoPoint."""
    cleaned = (query or "").strip()
    if not cleaned:
        raise GeocodingError("Location cannot be empty.")

    results = search_places(cleaned, limit=1)
    if not results:
        raise GeocodingError(f"Could not find geographic coordinates for '{cleaned}'.")
    return results[0]
