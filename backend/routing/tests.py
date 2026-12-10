from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase
from django.utils import timezone as dj_timezone
from rest_framework.test import APITestCase

from routing.services.checkpoints import sample_checkpoints
from routing.services.recommendation import recommend_best_route
from routing.services.risk import (
    RISK_HIGH,
    RISK_LOW,
    RISK_MODERATE,
    RISK_NO_TRAVEL,
    RISK_SEVERE,
    classify_checkpoint_risk,
    classify_rain,
    classify_snow,
    classify_wind,
)
from routing.services.weather import (
    attach_weather_to_checkpoints,
    round_eta_to_nearest_hour_utc,
)


class RiskThresholdTests(SimpleTestCase):
    def test_wind_thresholds(self):
        self.assertEqual(classify_wind(0.0)[0], RISK_LOW)
        self.assertEqual(classify_wind(24.99)[0], RISK_LOW)
        self.assertEqual(classify_wind(25.0)[0], RISK_MODERATE)
        self.assertEqual(classify_wind(34.99)[0], RISK_MODERATE)
        self.assertEqual(classify_wind(35.0)[0], RISK_HIGH)
        self.assertEqual(classify_wind(44.99)[0], RISK_HIGH)
        self.assertEqual(classify_wind(45.0)[0], RISK_SEVERE)
        self.assertEqual(classify_wind(54.99)[0], RISK_SEVERE)
        self.assertEqual(classify_wind(55.0)[0], RISK_NO_TRAVEL)
        self.assertEqual(classify_wind(75.0)[0], RISK_NO_TRAVEL)

    def test_rain_thresholds(self):
        self.assertEqual(classify_rain(0.0)[0], RISK_LOW)
        self.assertEqual(classify_rain(0.09)[0], RISK_LOW)
        self.assertEqual(classify_rain(0.10)[0], RISK_MODERATE)
        self.assertEqual(classify_rain(0.24)[0], RISK_MODERATE)
        self.assertEqual(classify_rain(0.25)[0], RISK_HIGH)
        self.assertEqual(classify_rain(0.49)[0], RISK_HIGH)
        self.assertEqual(classify_rain(0.50)[0], RISK_SEVERE)
        self.assertEqual(classify_rain(1.00)[0], RISK_SEVERE)
        self.assertEqual(classify_rain(1.01)[0], RISK_NO_TRAVEL)

    def test_snow_thresholds(self):
        self.assertEqual(classify_snow(0.0)[0], RISK_LOW)
        self.assertEqual(classify_snow(0.49)[0], RISK_LOW)
        self.assertEqual(classify_snow(0.50)[0], RISK_MODERATE)
        self.assertEqual(classify_snow(0.99)[0], RISK_MODERATE)
        self.assertEqual(classify_snow(1.00)[0], RISK_HIGH)
        self.assertEqual(classify_snow(1.99)[0], RISK_HIGH)
        self.assertEqual(classify_snow(2.00)[0], RISK_SEVERE)
        self.assertEqual(classify_snow(3.00)[0], RISK_SEVERE)
        self.assertEqual(classify_snow(3.01)[0], RISK_NO_TRAVEL)

    def test_max_across_wind_rain_snow(self):
        res = classify_checkpoint_risk(
            wind_mph=10.0, rain_in_hr=0.30, snow_in_hr=2.5, load_weight_lbs=20000
        )
        self.assertEqual(res["risk_level"], RISK_SEVERE)
        self.assertEqual(res["risk_label"], "Severe")
        self.assertIsNone(res["load_rule_triggered"])


class LoadRuleTests(SimpleTestCase):
    def test_wind_55_no_travel_any_load(self):
        for weight in (0, 15000, 30000, 45000):
            res = classify_checkpoint_risk(55.0, 0.0, 0.0, weight)
            self.assertEqual(res["risk_level"], RISK_NO_TRAVEL)
            self.assertIsNotNone(res["load_rule_triggered"])

    def test_wind_45_to_54_with_30000_boundary(self):
        # Exactly 30,000 lb -> stays Severe (not > 30,000)
        at_limit = classify_checkpoint_risk(45.0, 0.0, 0.0, 30000)
        self.assertEqual(at_limit["risk_level"], RISK_SEVERE)
        self.assertIsNone(at_limit["load_rule_triggered"])

        # 30,001 lb -> upgraded to No Travel
        over_limit = classify_checkpoint_risk(45.0, 0.0, 0.0, 30001)
        self.assertEqual(over_limit["risk_level"], RISK_NO_TRAVEL)
        self.assertIn("30,000 lb", over_limit["load_rule_triggered"])

        # Upper end 54.9 mph with > 30,000 lb -> No Travel
        upper = classify_checkpoint_risk(54.9, 0.0, 0.0, 35000)
        self.assertEqual(upper["risk_level"], RISK_NO_TRAVEL)

    def test_wind_35_to_44_with_40000_boundary(self):
        # Exactly 40,000 lb -> stays High
        at_limit = classify_checkpoint_risk(35.0, 0.0, 0.0, 40000)
        self.assertEqual(at_limit["risk_level"], RISK_HIGH)
        self.assertIsNone(at_limit["load_rule_triggered"])

        # 40,001 lb -> upgraded to Severe
        over_limit = classify_checkpoint_risk(35.0, 0.0, 0.0, 40001)
        self.assertEqual(over_limit["risk_level"], RISK_SEVERE)
        self.assertIn("40,000 lb", over_limit["load_rule_triggered"])

        # If already No Travel from extreme rain, load rule does not downgrade it
        already_no_travel = classify_checkpoint_risk(40.0, 1.5, 0.0, 45000)
        self.assertEqual(already_no_travel["risk_level"], RISK_NO_TRAVEL)


class CheckpointSamplingTests(SimpleTestCase):
    def setUp(self):
        # Roughly 100 miles north-south line
        self.coords = [[-90.0, 40.0], [-90.0, 40.725], [-90.0, 41.45]]
        self.departure = datetime(2026, 12, 9, 12, 0, 0, tzinfo=timezone.utc)

    def test_sampling_intervals_10_25_50(self):
        for interval, expected_count in [(10, 11), (25, 5), (50, 3)]:
            cps = sample_checkpoints(
                coordinates=self.coords,
                total_distance_miles=100.0,
                total_duration_seconds=7200,
                departure_time=self.departure,
                interval_miles=interval,
            )
            self.assertEqual(len(cps), expected_count)
            self.assertEqual(cps[0]["distance_miles"], 0.0)
            self.assertEqual(cps[-1]["distance_miles"], 100.0)
            self.assertEqual(cps[0]["eta"], self.departure)
            self.assertEqual(cps[-1]["eta"], self.departure + timedelta(hours=2))
            total_seg = sum(cp["segment_miles"] for cp in cps)
            self.assertAlmostEqual(total_seg, 100.0, places=2)

    def test_non_multiple_total_distance_includes_end(self):
        cps = sample_checkpoints(
            coordinates=self.coords,
            total_distance_miles=62.0,
            total_duration_seconds=3600,
            departure_time=self.departure,
            interval_miles=25,
        )
        distances = [cp["distance_miles"] for cp in cps]
        self.assertEqual(distances, [0.0, 25.0, 50.0, 62.0])
        self.assertAlmostEqual(
            sum(cp["segment_miles"] for cp in cps), 62.0, places=2
        )
        # Check midpoint ETA interpolation: 25/62 * 3600s
        expected_eta_1 = self.departure + timedelta(seconds=3600 * (25.0 / 62.0))
        self.assertAlmostEqual(
            (cps[1]["eta"] - expected_eta_1).total_seconds(), 0.0, places=3
        )


class RecommendationTieBreakingTests(SimpleTestCase):
    def _make_route(self, idx, duration, segments):
        return {
            "index": idx,
            "name": f"Route {idx + 1}",
            "duration_seconds": duration,
            "checkpoints": [
                {"risk_level": level, "segment_miles": miles}
                for level, miles in segments
            ],
        }

    def test_avoids_no_travel_even_if_longer(self):
        r0 = self._make_route(0, 3600, [(RISK_NO_TRAVEL, 5.0), (RISK_LOW, 95.0)])
        r1 = self._make_route(1, 7200, [(RISK_SEVERE, 40.0), (RISK_LOW, 60.0)])
        routes, rec = recommend_best_route([r0, r1])
        self.assertEqual(rec["recommended_route_index"], 1)
        self.assertFalse(rec["all_routes_no_travel"])
        self.assertTrue(routes[1]["is_recommended"])

    def test_all_routes_no_travel_warns_clearly(self):
        r0 = self._make_route(0, 3600, [(RISK_NO_TRAVEL, 10.0), (RISK_SEVERE, 20.0)])
        r1 = self._make_route(1, 4000, [(RISK_NO_TRAVEL, 25.0), (RISK_LOW, 50.0)])
        _, rec = recommend_best_route([r0, r1])
        self.assertTrue(rec["all_routes_no_travel"])
        self.assertIsNotNone(rec["warning"])
        self.assertEqual(rec["recommended_route_index"], 1)

    def test_tie_break_severe_then_high_then_avg_risk_then_time(self):
        # 1) Fewest Severe miles wins
        r0 = self._make_route(0, 3000, [(RISK_SEVERE, 10.0), (RISK_LOW, 90.0)])
        r1 = self._make_route(1, 4000, [(RISK_SEVERE, 5.0), (RISK_HIGH, 50.0), (RISK_LOW, 45.0)])
        _, rec = recommend_best_route([r0, r1])
        self.assertEqual(rec["recommended_route_index"], 1)

        # 2) Same Severe (0), Fewest High miles wins
        r0 = self._make_route(0, 3000, [(RISK_HIGH, 15.0), (RISK_LOW, 85.0)])
        r1 = self._make_route(1, 4000, [(RISK_HIGH, 10.0), (RISK_MODERATE, 80.0), (RISK_LOW, 10.0)])
        _, rec = recommend_best_route([r0, r1])
        self.assertEqual(rec["recommended_route_index"], 1)

        # 3) Same Severe (0) & High (0), Lowest avg_risk wins
        r0 = self._make_route(0, 3000, [(RISK_MODERATE, 50.0), (RISK_LOW, 50.0)])  # avg 0.5
        r1 = self._make_route(1, 4000, [(RISK_MODERATE, 20.0), (RISK_LOW, 80.0)])  # avg 0.2
        _, rec = recommend_best_route([r0, r1])
        self.assertEqual(rec["recommended_route_index"], 1)

        # 4) Same Severe, High, avg_risk -> Shortest duration wins
        r0 = self._make_route(0, 5000, [(RISK_MODERATE, 20.0), (RISK_LOW, 80.0)])
        r1 = self._make_route(1, 4200, [(RISK_MODERATE, 20.0), (RISK_LOW, 80.0)])
        _, rec = recommend_best_route([r0, r1])
        self.assertEqual(rec["recommended_route_index"], 1)


class WeatherUnitConversionTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_round_eta_to_nearest_hour(self):
        dt1 = datetime(2026, 12, 9, 14, 29, 0, tzinfo=timezone.utc)
        dt2 = datetime(2026, 12, 9, 14, 30, 0, tzinfo=timezone.utc)
        self.assertEqual(round_eta_to_nearest_hour_utc(dt1).hour, 14)
        self.assertEqual(round_eta_to_nearest_hour_utc(dt2).hour, 15)

    @patch("routing.services.weather.requests.get")
    def test_snowfall_cm_to_inch_conversion_and_batching(self, mock_get):
        mock_get.return_value.status_code = 200
        mock_get.return_value.raise_for_status.return_value = None
        mock_get.return_value.json.return_value = {
            "hourly": {
                "time": ["2026-12-09T15:00"],
                "wind_speed_10m": [32.0],
                "rain": [0.15],
                "snowfall": [5.08],  # 5.08 cm / 2.54 = 2.00 in/hr
            }
        }

        cps = [{
            "index": 0,
            "lat": 41.88,
            "lon": -87.63,
            "eta": datetime(2026, 12, 9, 14, 45, 0, tzinfo=timezone.utc),
        }]
        attach_weather_to_checkpoints(cps)
        self.assertEqual(cps[0]["wind_mph"], 32.0)
        self.assertEqual(cps[0]["rain_in_hr"], 0.15)
        self.assertAlmostEqual(cps[0]["snow_in_hr"], 2.0, places=3)
        self.assertEqual(cps[0]["matched_forecast_hour"], "2026-12-09T15:00")
        self.assertEqual(mock_get.call_count, 1)


class RoutePlanAPITests(APITestCase):
    def setUp(self):
        cache.clear()

    def test_health_endpoint(self):
        resp = self.client.get("/api/health/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"status": "ok"})

    def test_rejects_departure_beyond_48_hours(self):
        future = (dj_timezone.now() + timedelta(hours=50)).isoformat()
        resp = self.client.post(
            "/api/routes/plan/",
            {
                "origin": {"lat": 41.88, "lon": -87.63},
                "destination": {"lat": 43.04, "lon": -87.91},
                "departure_time": future,
                "load_weight": 35000,
                "interval_miles": 25,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_rejects_invalid_interval(self):
        resp = self.client.post(
            "/api/routes/plan/",
            {
                "origin": {"lat": 41.88, "lon": -87.63},
                "destination": {"lat": 43.04, "lon": -87.91},
                "load_weight": 35000,
                "interval_miles": 15,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    @patch("routing.views.build_corridor_heatmap")
    @patch("routing.views.attach_weather_to_checkpoints")
    @patch("routing.views.fetch_routes")
    def test_plan_routes_success(self, mock_routes, mock_weather, mock_heatmap):
        mock_routes.return_value = [
            {
                "index": 0,
                "name": "Route 1",
                "summary": "I-94 W",
                "distance_miles": 50.0,
                "duration_seconds": 3600,
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[-87.63, 41.88], [-87.91, 42.50]],
                },
                "coordinates": [[-87.63, 41.88], [-87.91, 42.50]],
            }
        ]

        def add_weather(cps):
            for cp in cps:
                cp["wind_mph"] = 36.0
                cp["rain_in_hr"] = 0.0
                cp["snow_in_hr"] = 0.0
            return cps

        mock_weather.side_effect = add_weather
        mock_heatmap.return_value = {
            "hours": ["2026-12-09T15:00:00Z"],
            "points": [[41.88, -87.63]],
            "intensities": [[0.65]],
        }

        resp = self.client.post(
            "/api/routes/plan/",
            {
                "origin": {"lat": 41.88, "lon": -87.63, "label": "Chicago, IL"},
                "destination": {"lat": 42.50, "lon": -87.91, "label": "Kenosha, WI"},
                "load_weight": 42000,
                "interval_miles": 25,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(len(body["routes"]), 1)
        self.assertTrue(body["routes"][0]["is_recommended"])
        # Load rule (> 40,000 lb + 36 mph wind) -> upgraded to Severe (3)
        self.assertEqual(body["routes"][0]["checkpoints"][0]["risk_level"], RISK_SEVERE)
        self.assertGreater(body["routes"][0]["metrics"]["severe_miles"], 0.0)

    def test_reverse_geocode_rejects_invalid_params(self):
        resp = self.client.get("/api/geocode/reverse/?lat=abc&lon=0")
        self.assertEqual(resp.status_code, 400)

        out_of_range = self.client.get("/api/geocode/reverse/?lat=120&lon=0")
        self.assertEqual(out_of_range.status_code, 400)

    @patch("routing.views.reverse_geocode")
    def test_reverse_geocode_success(self, mock_rev):
        mock_rev.return_value = {
            "label": "100 Main St, Chicago, Illinois, United States",
            "lat": 41.8818,
            "lon": -87.6231,
            "city": "Chicago",
            "state": "Illinois",
            "country": "United States",
        }
        resp = self.client.get("/api/geocode/reverse/?lat=41.8818&lon=-87.6231")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            resp.json()["result"]["label"],
            "100 Main St, Chicago, Illinois, United States",
        )
