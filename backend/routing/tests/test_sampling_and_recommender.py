from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase

from routing.services.recommender import rank_and_recommend_routes, summarize_route_risk
from routing.services.risk import RiskLevel
from routing.services.sampling import sample_route_checkpoints
from routing.services.weather import extract_weather_at_time


class SamplingAndWeatherInterpolationTests(SimpleTestCase):
    def test_sampling_supports_10_25_and_50_mile_intervals_and_conserves_distance(self):
        # ~100 mile segment along 41.88N from -88.0 to -86.0
        coords = [[-88.0, 41.88], [-87.0, 41.88], [-86.0, 41.88]]
        departure = datetime(2026, 12, 2, 8, 0, tzinfo=timezone.utc)

        for interval in (10, 25, 50):
            total_miles, cps = sample_route_checkpoints(
                coordinates_lng_lat=coords,
                duration_seconds=7200.0,
                departure_dt=departure,
                interval_miles=interval,
            )
            self.assertGreater(total_miles, 95.0)
            self.assertEqual(cps[0].mile_marker, 0.0)
            self.assertEqual(cps[0].eta, departure)
            self.assertEqual(cps[-1].eta, departure + timedelta(seconds=7200.0))
            self.assertAlmostEqual(
                sum(cp.segment_miles for cp in cps),
                total_miles,
                places=2,
            )
            if len(cps) > 2:
                self.assertEqual(cps[1].mile_marker, float(interval))

    def test_rejects_invalid_sampling_interval(self):
        with self.assertRaises(ValueError):
            sample_route_checkpoints(
                [[-88.0, 41.88], [-87.0, 41.88]],
                3600.0,
                datetime(2026, 12, 2, 8, 0, tzinfo=timezone.utc),
                15,
            )

    def test_linear_weather_interpolation_between_hours(self):
        hourly = {
            "time": ["2026-12-02T08:00", "2026-12-02T09:00"],
            "wind_speed_10m": [20.0, 40.0],
            "wind_gusts_10m": [30.0, 50.0],
            "rain": [0.0, 0.40],
            "snowfall": [0.0, 1.0],
            "temperature_2m": [32.0, 28.0],
            "weather_code": [3, 63],
        }
        snap = extract_weather_at_time(hourly, datetime(2026, 12, 2, 8, 30, tzinfo=timezone.utc))
        self.assertAlmostEqual(snap.wind_mph, 30.0)
        self.assertAlmostEqual(snap.rain_in_hr, 0.20)
        self.assertAlmostEqual(snap.snow_in_hr, 0.50)


class RouteRecommenderTests(SimpleTestCase):
    @staticmethod
    def _route(route_id, name, severe, high, avg_risk, duration_min, no_travel=0.0):
        return {
            "route_id": route_id,
            "name": name,
            "duration_minutes": duration_min,
            "summary": {
                "low_miles": 100.0,
                "moderate_miles": 0.0,
                "high_miles": high,
                "severe_miles": severe,
                "no_travel_miles": no_travel,
                "average_risk_score": avg_risk,
                "max_risk_level": "No Travel" if no_travel > 0 else "Severe",
                "is_passable": no_travel == 0.0,
            },
        }

    def test_recommendation_tie_breakers_follow_exact_four_tier_order(self):
        routes = [
            self._route("route-a", "Route A", severe=25.0, high=0.0, avg_risk=0.5, duration_min=200.0),
            self._route("route-b", "Route B", severe=0.0, high=30.0, avg_risk=0.8, duration_min=300.0),
            self._route("route-c", "Route C", severe=0.0, high=10.0, avg_risk=0.9, duration_min=350.0),
        ]
        ranked, rec = rank_and_recommend_routes(routes)
        self.assertEqual(rec["recommended_route_id"], "route-c")
        self.assertTrue(next(r for r in ranked if r["route_id"] == "route-c")["is_recommended"])

    def test_no_travel_route_loses_to_passable_route(self):
        routes = [
            self._route("route-a", "Route A", severe=0.0, high=0.0, avg_risk=0.2, duration_min=180.0, no_travel=10.0),
            self._route("route-b", "Route B", severe=20.0, high=10.0, avg_risk=1.2, duration_min=240.0, no_travel=0.0),
        ]
        _, rec = rank_and_recommend_routes(routes)
        self.assertEqual(rec["recommended_route_id"], "route-b")

    def test_summarize_route_risk_computes_weighted_averages(self):
        cps = [
            {"segment_miles": 25.0, "risk": {"score": int(RiskLevel.LOW)}},
            {"segment_miles": 25.0, "risk": {"score": int(RiskLevel.SEVERE)}},
        ]
        summary = summarize_route_risk(cps, 50.0)
        self.assertEqual(summary.low_miles, 25.0)
        self.assertEqual(summary.severe_miles, 25.0)
        self.assertAlmostEqual(summary.average_risk_score, 1.5)
        self.assertTrue(summary.is_passable)
