from typing import Any, Dict, List

import requests
from django.conf import settings

_session = requests.Session()
_session.headers.update({'User-Agent': 'FuelRoute/1.0 (route-planner)'})


def get_route(
    start_lat: float,
    start_lon: float,
    end_lat: float,
    end_lon: float,
) -> Dict[str, Any]:
    """
    Single OSRM call. Returns dict with:
      - distance_meters: float
      - duration_seconds: float
      - polyline: List[Dict] with keys 'lat', 'lon'
    """
    url = (
        f"{settings.OSRM_BASE_URL}/route/v1/driving/"
        f"{start_lon},{start_lat};{end_lon},{end_lat}"
    )
    resp = _session.get(
        url,
        params={'overview': 'full', 'geometries': 'geojson'},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()

    if data.get('code') != 'Ok' or not data.get('routes'):
        raise ValueError(f"OSRM returned no route: {data.get('code')}")

    route = data['routes'][0]
    # OSRM geojson coordinates are [lon, lat]
    coords: List[List[float]] = route['geometry']['coordinates']
    polyline = [{'lat': c[1], 'lon': c[0]} for c in coords]

    return {
        'distance_meters': route['distance'],
        'duration_seconds': route['duration'],
        'polyline': polyline,
    }
