from concurrent.futures import ThreadPoolExecutor
from typing import Optional, Tuple

import requests
from django.core.cache import cache

_session = requests.Session()
_session.headers.update({'User-Agent': 'FuelRoute/1.0 (route-planner)'})

_CACHE_TTL = 60 * 60 * 24 * 7  # 7 days


def _geocode_single(location: str) -> Optional[Tuple[float, float]]:
    cache_key = f"geocode:{location.lower().strip()}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        resp = _session.get(
            'https://nominatim.openstreetmap.org/search',
            params={
                'q': location,
                'countrycodes': 'us',
                'format': 'json',
                'limit': 1,
            },
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        if not data:
            return None
        result = (float(data[0]['lat']), float(data[0]['lon']))
        cache.set(cache_key, result, _CACHE_TTL)
        return result
    except Exception:
        return None


def geocode_parallel(
    start: str, end: str
) -> Tuple[Optional[Tuple[float, float]], Optional[Tuple[float, float]]]:
    """Geocode start and end in parallel. Returns (start_coords, end_coords)."""
    with ThreadPoolExecutor(max_workers=2) as executor:
        start_future = executor.submit(_geocode_single, start)
        end_future   = executor.submit(_geocode_single, end)
        return start_future.result(), end_future.result()
