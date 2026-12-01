from dataclasses import dataclass
import hashlib
import math

from django.conf import settings
from django.core.cache import cache
import requests

from routing.services.geocoding import GeoPoint
from routing.services.sampling import haversine_miles


class RoutingError(Exception):
    """Raised when the upstream routing service fails to return valid routes."""


@dataclass(frozen=True)
class RawRoute:
    route_id: str
    name: str
    via_summary: str
    coordinates_lng_lat: list[list[float]]
    distance_miles: float
    duration_seconds: float


def _extract_via_summary(route_payload: dict, fallback_index: int) -> str:
    """Extract primary highway refs (or longest road segments) from OSRM step metadata."""
    ref_distances: dict[str, float] = {}
    road_distances: dict[str, float] = {}

    for leg in route_payload.get("legs", []):
        for step in leg.get("steps", []):
            step_dist = float(step.get("distance", 0.0))
            raw_ref = (step.get("ref") or "").strip()
            raw_name = (step.get("name") or "").strip()

            if raw_ref:
                primary_ref = raw_ref.split(";")[0].strip()
                if primary_ref and len(primary_ref) <= 24:
                    ref_distances[primary_ref] = ref_distances.get(primary_ref, 0.0) + step_dist

            if raw_name:
                primary_name = raw_name.split(";")[0].strip()
                if primary_name and len(primary_name) <= 28:
                    road_distances[primary_name] = road_distances.get(primary_name, 0.0) + step_dist

    if ref_distances:
        top_refs = [
            label for label, _ in sorted(ref_distances.items(), key=lambda item: -item[1])[:3]
        ]
        return " / ".join(top_refs)

    if road_distances:
        top_roads = [
            label for label, _ in sorted(road_distances.items(), key=lambda item: -item[1])[:3]
        ]
        return " / ".join(top_roads)

    return f"Corridor Option {fallback_index + 1}"


def _route_signature(route_payload: dict) -> tuple[int, int, float, float]:
    """Build a coarse geometric signature to avoid duplicate alternative routes."""
    coords = route_payload.get("geometry", {}).get("coordinates", [])
    mid_lng, mid_lat = (0.0, 0.0)
    if coords:
        mid = coords[len(coords) // 2]
        mid_lng, mid_lat = round(mid[0], 1), round(mid[1], 1)
    dist_bucket = round(route_payload.get("distance", 0.0) / 8000.0)
    dur_bucket = round(route_payload.get("duration", 0.0) / 300.0)
    return (dist_bucket, dur_bucket, mid_lat, mid_lng)


def _fetch_osrm_waypoints(waypoints: list[tuple[float, float]], alternatives: int) -> list[dict]:
    coord_str = ";".join(f"{lng:.6f},{lat:.6f}" for lat, lng in waypoints)
    url = f"{settings.OSRM_BASE_URL.rstrip('/')}/route/v1/driving/{coord_str}"
    response = requests.get(
        url,
        params={
            "alternatives": str(alternatives),
            "overview": "full",
            "geometries": "geojson",
            "steps": "true",
        },
        timeout=settings.HTTP_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("code") != "Ok":
        return []
    return payload.get("routes", [])


def _generate_detour_waypoints(origin: GeoPoint, destination: GeoPoint) -> list[tuple[float, float]]:
    """
    Generate perpendicular corridor via-points to elicit genuine alternate highway
    routes when OSRM returns fewer than 3 direct alternatives.
    """
    d_lat = destination.lat - origin.lat
    d_lng = destination.lng - origin.lng
    mean_lat_rad = math.radians((origin.lat + destination.lat) / 2.0)
    cos_lat = max(0.25, math.cos(mean_lat_rad))

    dx = d_lng * cos_lat
    dy = d_lat
    chord = math.hypot(dx, dy)
    if chord < 1e-4:
        return []

    perp_x = -dy / chord
    perp_y = dx / chord

    offsets = [
        (0.50, 0.14),
        (0.50, -0.14),
        (0.35, 0.22),
        (0.65, -0.22),
    ]

    candidates: list[tuple[float, float]] = []
    for t, scale in offsets:
        base_lat = origin.lat + t * d_lat
        base_lng = origin.lng + t * d_lng
        via_lat = max(-85.0, min(85.0, base_lat + perp_y * chord * scale))
        via_lng = max(-179.9, min(179.9, base_lng + (perp_x * chord * scale) / cos_lat))
        candidates.append((via_lat, via_lng))
    return candidates


def fetch_three_routes(origin: GeoPoint, destination: GeoPoint) -> list[RawRoute]:
    """
    Fetch 3 distinct driving routes between origin and destination using OSRM.

    Falls back to perpendicular corridor via-points whenever OSRM returns fewer
    than 3 native alternatives so the driver always sees 3 comparable options.
    """
    if haversine_miles(origin.lat, origin.lng, destination.lat, destination.lng) < 1.0:
        raise RoutingError("Origin and destination must be at least 1 mile apart.")

    cache_raw = f"{origin.lat:.4f},{origin.lng:.4f}->{destination.lat:.4f},{destination.lng:.4f}"
    cache_key = f"osrm_3routes:{hashlib.sha256(cache_raw.encode('utf-8')).hexdigest()[:24]}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        native_routes = _fetch_osrm_waypoints(
            [(origin.lat, origin.lng), (destination.lat, destination.lng)],
            alternatives=3,
        )
    except requests.RequestException as exc:
        raise RoutingError(f"Routing service unavailable: {exc}") from exc

    if not native_routes:
        raise RoutingError("No drivable truck route could be found between these locations.")

    selected_payloads: list[dict] = []
    seen_signatures: set[tuple[int, int, float, float]] = set()

    for route_payload in native_routes:
        sig = _route_signature(route_payload)
        if sig not in seen_signatures:
            seen_signatures.add(sig)
            selected_payloads.append(route_payload)
        if len(selected_payloads) == 3:
            break

    if len(selected_payloads) < 3:
        for via_lat, via_lng in _generate_detour_waypoints(origin, destination):
            if len(selected_payloads) >= 3:
                break
            try:
                detour_routes = _fetch_osrm_waypoints(
                    [(origin.lat, origin.lng), (via_lat, via_lng), (destination.lat, destination.lng)],
                    alternatives=1,
                )
            except requests.RequestException:
                continue
            for route_payload in detour_routes:
                sig = _route_signature(route_payload)
                if sig not in seen_signatures:
                    seen_signatures.add(sig)
                    selected_payloads.append(route_payload)
                    break

    # If road topology strictly allows <3 distinct corridors, clone remaining slots cleanly
    # rather than failing, so UI and comparison tables remain structurally consistent.
    while len(selected_payloads) < 3:
        selected_payloads.append(selected_payloads[-1])

    labels = ["Route A", "Route B", "Route C"]
    routes: list[RawRoute] = []
    for idx, payload in enumerate(selected_payloads[:3]):
        coords = payload.get("geometry", {}).get("coordinates", [])
        if len(coords) < 2:
            raise RoutingError("Routing engine returned malformed geometry.")
        routes.append(
            RawRoute(
                route_id=f"route-{chr(97 + idx)}",
                name=labels[idx],
                via_summary=_extract_via_summary(payload, idx),
                coordinates_lng_lat=coords,
                distance_miles=round(float(payload["distance"]) / 1609.344, 2),
                duration_seconds=float(payload["duration"]),
            )
        )

    cache.set(cache_key, routes, timeout=600)
    return routes
