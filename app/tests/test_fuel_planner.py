import math
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'fuel_route.settings')
django.setup()

from routes.services.fuel_planner import _haversine_miles, _meters_to_miles


def test_haversine_known_distance():
    # NYC to LA is approximately 2445 miles as-the-crow-flies
    miles = _haversine_miles(40.7128, -74.0060, 34.0522, -118.2437)
    assert 2400 < miles < 2500


def test_haversine_zero_distance():
    miles = _haversine_miles(40.0, -74.0, 40.0, -74.0)
    assert miles == 0.0


def test_meters_to_miles():
    assert abs(_meters_to_miles(1609.344) - 1.0) < 0.001


def test_haversine_symmetry():
    a = _haversine_miles(40.0, -74.0, 34.0, -118.0)
    b = _haversine_miles(34.0, -118.0, 40.0, -74.0)
    assert abs(a - b) < 0.001
