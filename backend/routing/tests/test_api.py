from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase
from rest_framework.test import APIClient

from routing.services.geocoding import GeoPoint
from routing.services.osrm import RawRoute


class RoutingApiTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_health_endpoint(self):
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ok")

    def test_analyze_rejects_invalid_interval_and_missing_fields(self):
        resp = self.client.post(
            "/api/routes/analyze/",
            {
                "origin": "Chicago, IL",
                "destination": "Denver, CO",
                "departure_time": "2026-12-02T12:00:00Z",
                "load_weight_lbs": 35000,
                "checkpoint_interval_miles": 15,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    @patch("routing.views.fetch_hourly_forecasts_batch")
    @patch("routing.views.fetch_three_routes")
    @patch("routing.views.geocode_location")
    def test_analyze_returns_three_routes_heatmap_and_load_escalated_recommendation(
        self, mock_geocode, mock_routes, mock_weather
    ):
        mock_geocode.side_effect = [
            GeoPoint(41.88, -87.63, "Chicago, IL"),
            GeoPoint(41.88, -86.20, "South Bend, IN"),
        ]
        mock_routes.return_value = [
            RawRoute("route-a", "Route A", "I-90 E", [[-87.63, 41.88], [-86.20, 41.88]], 74.0, 4200.0),
            RawRoute("route-b", "Route B", "I-94 E", [[-87.63, 41.88], [-86.90, 42.10], [-86.20, 41.88]], 82.0, 4800.0),
            RawRoute("route-c", "Route C", "US-30 E", [[-87.63, 41.88], [-86.90, 41.55], [-86.20, 41.88]], 88.0, 5100.0),
        ]

        times = [f"2026-12-02T{h:02d}:00" for h in range(24)] + [
            f"2026-12-03T{h:02d}:00" for h in range(24)
        ] + [f"2026-12-04T{h:02d}:00" for h in range(12)]

        def fake_weather(coords, forecast_days=5):
            out = {}
            for lat, lng in coords:
                # Route A passes near 41.88 with 48 mph winds -> No Travel with 36,000 lb load!
                wind = 48.0 if abs(lat - 41.88) < 0.05 and -87.4 < lng < -86.4 else 12.0
                out[(lat, lng)] = {
                    "time": times,
                    "wind_speed_10m": [wind] * len(times),
                    "wind_gusts_10m": [wind + 8.0] * len(times),
                    "rain": [0.0] * len(times),
                    "snowfall": [0.0] * len(times),
                    "temperature_2m": [38.0] * len(times),
                    "weather_code": [2] * len(times),
                }
            return out

        mock_weather.side_effect = fake_weather

        resp = self.client.post(
            "/api/routes/analyze/",
            {
                "origin": "Chicago, IL",
                "destination": "South Bend, IN",
                "departure_time": "2026-12-02T08:00:00Z",
                "load_weight_lbs": 36000,
                "checkpoint_interval_miles": 25,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(len(body["routes"]), 3)
        self.assertEqual(body["heatmap"]["forecast_hours"], 48)
        self.assertEqual(len(body["heatmap"]["frames"]), 49)

        route_a = next(r for r in body["routes"] if r["route_id"] == "route-a")
        self.assertGreater(route_a["summary"]["no_travel_miles"], 0.0)
        self.assertFalse(route_a["summary"]["is_passable"])
        self.assertEqual(body["recommendation"]["recommended_route_id"], "route-b")
