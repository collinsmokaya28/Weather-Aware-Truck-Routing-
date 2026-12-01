from datetime import datetime, timezone
import math

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from routing.serializers import RouteAnalyzeRequestSerializer
from routing.services.corridor import build_corridor_grid_points, build_heatmap_timeline
from routing.services.geocoding import GeocodingError, geocode_location, search_places
from routing.services.osrm import RoutingError, fetch_three_routes
from routing.services.recommender import rank_and_recommend_routes, summarize_route_risk
from routing.services.risk import assess_checkpoint_risk
from routing.services.sampling import sample_route_checkpoints
from routing.services.weather import (
    WeatherError,
    extract_weather_at_time,
    fetch_hourly_forecasts_batch,
)


@api_view(["GET"])
def health_check(_request):
    return Response({"status": "ok", "service": "weather-aware-truck-routing"})


@api_view(["GET"])
def geocode_suggestions(request):
    query = request.query_params.get("q", "").strip()
    if len(query) < 2:
        return Response({"results": []})
    places = search_places(query, limit=5)
    return Response({"results": [place.to_dict() for place in places]})


@api_view(["POST"])
def analyze_routes(request):
    serializer = RouteAnalyzeRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {"error": "Invalid route analysis parameters.", "details": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    data = serializer.validated_data
    departure_dt: datetime = data["departure_time"]
    load_weight_lbs: float = data["load_weight_lbs"]
    interval_miles: int = int(data["checkpoint_interval_miles"])

    try:
        origin = geocode_location(data["origin"])
        destination = geocode_location(data["destination"])
        raw_routes = fetch_three_routes(origin, destination)
    except GeocodingError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    except RoutingError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

    sampled_by_route = []
    all_coords: list[tuple[float, float]] = []

    for raw in raw_routes:
        total_miles, checkpoints = sample_route_checkpoints(
            coordinates_lng_lat=raw.coordinates_lng_lat,
            duration_seconds=raw.duration_seconds,
            departure_dt=departure_dt,
            interval_miles=interval_miles,
        )
        sampled_by_route.append((raw, total_miles, checkpoints))
        for cp in checkpoints:
            all_coords.append((cp.lat, cp.lng))

    corridor_grid = build_corridor_grid_points(raw_routes)
    all_coords.extend(corridor_grid)

    # Calculate forecast days needed to cover both the longest trip ETA and the 48h slider.
    now_utc = datetime.now(timezone.utc)
    max_eta = max(
        (cp.eta for _, _, cps in sampled_by_route for cp in cps),
        default=departure_dt,
    )
    furthest_target = max(max_eta, departure_dt)
    hours_from_now = max(48.0, (furthest_target - now_utc).total_seconds() / 3600.0 + 48.0)
    forecast_days = max(3, min(14, int(math.ceil(hours_from_now / 24.0)) + 1))

    try:
        forecasts_by_coord = fetch_hourly_forecasts_batch(all_coords, forecast_days=forecast_days)
    except WeatherError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

    analyzed_routes: list[dict] = []
    for raw, total_miles, checkpoints in sampled_by_route:
        checkpoint_payloads: list[dict] = []
        for cp in checkpoints:
            hourly = forecasts_by_coord.get((cp.lat, cp.lng), {})
            snap = extract_weather_at_time(hourly, cp.eta)
            risk = assess_checkpoint_risk(
                wind_mph=snap.wind_mph,
                rain_in_hr=snap.rain_in_hr,
                snow_in_hr=snap.snow_in_hr,
                load_weight_lbs=load_weight_lbs,
            )
            checkpoint_payloads.append(
                {
                    "index": cp.index,
                    "lat": cp.lat,
                    "lng": cp.lng,
                    "mile_marker": cp.mile_marker,
                    "segment_miles": cp.segment_miles,
                    "eta": cp.eta.isoformat(),
                    "weather": {
                        "wind_mph": snap.wind_mph,
                        "wind_gusts_mph": snap.wind_gusts_mph,
                        "rain_in_hr": snap.rain_in_hr,
                        "snow_in_hr": snap.snow_in_hr,
                        "temperature_f": snap.temperature_f,
                        "weather_code": snap.weather_code,
                    },
                    "risk": risk.to_dict(),
                }
            )

        summary = summarize_route_risk(checkpoint_payloads, total_miles)
        final_eta = checkpoint_payloads[-1]["eta"] if checkpoint_payloads else departure_dt.isoformat()
        analyzed_routes.append(
            {
                "route_id": raw.route_id,
                "name": raw.name,
                "via_summary": raw.via_summary,
                "distance_miles": total_miles,
                "duration_minutes": round(raw.duration_seconds / 60.0, 1),
                "eta": final_eta,
                "geometry": [[lat, lng] for lng, lat in raw.coordinates_lng_lat],
                "checkpoints": checkpoint_payloads,
                "summary": summary.to_dict(),
            }
        )

    routes_with_ranks, recommendation = rank_and_recommend_routes(analyzed_routes)
    heatmap_frames = build_heatmap_timeline(
        grid_points=corridor_grid,
        forecasts_by_coord=forecasts_by_coord,
        departure_dt=departure_dt,
        load_weight_lbs=load_weight_lbs,
    )

    return Response(
        {
            "origin": origin.to_dict(),
            "destination": destination.to_dict(),
            "departure_time": departure_dt.isoformat(),
            "load_weight_lbs": load_weight_lbs,
            "checkpoint_interval_miles": interval_miles,
            "recommendation": recommendation,
            "routes": routes_with_ranks,
            "heatmap": {
                "forecast_hours": 48,
                "grid_point_count": len(corridor_grid),
                "frames": heatmap_frames,
            },
        }
    )
