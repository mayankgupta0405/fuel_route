import os
from unittest.mock import MagicMock, patch

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fuel_route.settings")
django.setup()

from django.core.cache import cache
from routes.services.geocoder import _geocode_single, geocode_parallel


def setup_function():
    cache.clear()


def test_geocode_single_returns_lat_lon():
    mock_resp = MagicMock()
    mock_resp.json.return_value = [{"lat": "40.7128", "lon": "-74.0060"}]
    mock_resp.raise_for_status.return_value = None

    with patch("routes.services.geocoder._session") as mock_session:
        mock_session.get.return_value = mock_resp
        result = _geocode_single("New York, NY")

    assert result == (40.7128, -74.0060)


def test_geocode_single_caches_result():
    mock_resp = MagicMock()
    mock_resp.json.return_value = [{"lat": "34.0522", "lon": "-118.2437"}]
    mock_resp.raise_for_status.return_value = None

    with patch("routes.services.geocoder._session") as mock_session:
        mock_session.get.return_value = mock_resp
        _geocode_single("Los Angeles, CA")
        _geocode_single("Los Angeles, CA")  # second call
        assert mock_session.get.call_count == 1  # only called once


def test_geocode_single_returns_none_on_empty_response():
    mock_resp = MagicMock()
    mock_resp.json.return_value = []
    mock_resp.raise_for_status.return_value = None

    with patch("routes.services.geocoder._session") as mock_session:
        mock_session.get.return_value = mock_resp
        result = _geocode_single("Nonexistent Place XYZ")

    assert result is None


def test_geocode_parallel_returns_both():
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.side_effect = [
        [{"lat": "40.7128", "lon": "-74.0060"}],
        [{"lat": "34.0522", "lon": "-118.2437"}],
    ]

    with patch("routes.services.geocoder._session") as mock_session:
        mock_session.get.return_value = mock_resp
        start, end = geocode_parallel("New York, NY", "Los Angeles, CA")

    assert start is not None
    assert end is not None
