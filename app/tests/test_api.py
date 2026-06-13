import json
import os
from unittest.mock import patch

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fuel_route.settings")

import django

django.setup()

from django.test import Client, TestCase


class RouteAPITest(TestCase):
    def setUp(self):
        self.client = Client()

    def test_missing_start_returns_400(self):
        resp = self.client.post(
            "/api/route/",
            data=json.dumps({"end": "Los Angeles, CA"}),
            content_type="application/json",
        )
        assert resp.status_code == 400

    def test_missing_end_returns_400(self):
        resp = self.client.post(
            "/api/route/",
            data=json.dumps({"start": "New York, NY"}),
            content_type="application/json",
        )
        assert resp.status_code == 400

    @patch("routes.views.geocode_parallel")
    def test_bad_geocode_returns_400(self, mock_geo):
        mock_geo.return_value = (None, None)
        resp = self.client.post(
            "/api/route/",
            data=json.dumps({"start": "Nowhere", "end": "Also Nowhere"}),
            content_type="application/json",
        )
        assert resp.status_code == 400

    @patch("routes.views.plan_fuel_stops")
    @patch("routes.views.get_route")
    @patch("routes.views.geocode_parallel")
    def test_successful_route_shape(self, mock_geo, mock_osrm, mock_plan):
        mock_geo.return_value = ((40.7128, -74.006), (34.0522, -118.2437))
        mock_osrm.return_value = {
            "distance_meters": 4490000,
            "duration_seconds": 144000,
            "polyline": [{"lat": 40.7, "lon": -74.0}, {"lat": 34.0, "lon": -118.0}],
        }
        mock_plan.return_value = [
            {
                "name": "TEST STOP",
                "address": "1 Main St",
                "city": "Tulsa",
                "state": "OK",
                "price_per_gallon": 3.099,
                "latitude": 36.1,
                "longitude": -95.9,
                "at_route_mile": 402.0,
                "gallons_purchased": 40.0,
                "leg_cost_usd": 123.96,
            }
        ]

        resp = self.client.post(
            "/api/route/",
            data=json.dumps({"start": "New York, NY", "end": "Los Angeles, CA"}),
            content_type="application/json",
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "start" in data
        assert "end" in data
        assert "route_summary" in data
        assert "fuel_stops" in data
        assert "route_geometry" in data
        assert data["route_summary"]["fuel_stops_count"] == 1
        assert data["fuel_stops"][0]["name"] == "TEST STOP"
