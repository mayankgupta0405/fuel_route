# FuelRoute Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Django 5.2 fuel-cost-optimized US road trip planner with interactive Leaflet map, optimal fuel stop selection, and a POST /api/route/ endpoint.

**Architecture:** Single Django app (`routes`) with three service modules (geocoder, router, fuel_planner), two management commands for one-time data setup, and a single-template SPA frontend. All station lookups are DB-only at request time — CSV import and Nominatim geocoding happen offline.

**Tech Stack:** Python 3.10, Django 5.2, Django REST Framework 3.16, SQLite, requests, whitenoise, django-cors-headers, Leaflet.js (CDN)

---

## File Map

| File | Responsibility |
|------|---------------|
| `manage.py` | Django entry point |
| `requirements.txt` | All dependencies pinned |
| `fuel_route/__init__.py` | Package marker |
| `fuel_route/settings.py` | All config including OSRM/vehicle constants |
| `fuel_route/urls.py` | Root URL conf |
| `fuel_route/wsgi.py` | WSGI application |
| `routes/__init__.py` | App package marker |
| `routes/apps.py` | AppConfig |
| `routes/models.py` | FuelStation model |
| `routes/admin.py` | Admin registration |
| `routes/urls.py` | App-level URL conf |
| `routes/views.py` | RouteView (APIView) + IndexView |
| `routes/services/__init__.py` | Package marker |
| `routes/services/geocoder.py` | Nominatim + LocMemCache + ThreadPoolExecutor |
| `routes/services/router.py` | OSRM single-call wrapper |
| `routes/services/fuel_planner.py` | Bounding-box SQL + haversine + stop selection |
| `routes/management/__init__.py` | Package marker |
| `routes/management/commands/__init__.py` | Package marker |
| `routes/management/commands/import_stations.py` | CSV → DB, deduplicate, US-only |
| `routes/management/commands/geocode_stations.py` | Nominatim geocode at 1 req/sec |
| `routes/templates/routes/index.html` | Full SPA (Leaflet, dark theme, sidebar) |
| `tests/__init__.py` | Test package |
| `tests/test_fuel_planner.py` | Unit tests for haversine + stop selection logic |
| `tests/test_geocoder.py` | Unit tests for geocoder cache behavior |
| `tests/test_api.py` | Integration test for POST /api/route/ |

---

### Task 1: Project Scaffold

**Files:**
- Create: `manage.py`
- Create: `requirements.txt`
- Create: `fuel_route/__init__.py`
- Create: `fuel_route/settings.py`
- Create: `fuel_route/urls.py`
- Create: `fuel_route/wsgi.py`

- [ ] **Step 1: Create `requirements.txt`**

```
Django==5.2
djangorestframework==3.16.0
django-cors-headers==4.3.1
whitenoise==6.7.0
requests==2.31.0
geopy==2.4.1
```

- [ ] **Step 2: Install dependencies**

```bash
pip install -r requirements.txt
```

Expected: All packages install without error.

- [ ] **Step 3: Create `manage.py`**

```python
#!/usr/bin/env python
import os
import sys


def main():
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'fuel_route.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
```

- [ ] **Step 4: Create `fuel_route/__init__.py`** (empty file)

- [ ] **Step 5: Create `fuel_route/settings.py`**

```python
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = 'django-insecure-fuelroute-dev-key-change-in-production'
DEBUG = True
ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'whitenoise.runserver_nostatic',
    'django.contrib.staticfiles',
    'rest_framework',
    'corsheaders',
    'routes',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'fuel_route.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'fuel_route.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

CORS_ALLOW_ALL_ORIGINS = True

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [],
    'DEFAULT_PERMISSION_CLASSES': [],
}

# FuelRoute configuration — all tunable constants live here
OSRM_BASE_URL               = 'http://router.project-osrm.org'
VEHICLE_MAX_RANGE_MILES     = 500
REFUEL_TRIGGER_MILES        = 400
STATION_SEARCH_RADIUS_MILES = 30
VEHICLE_MPG                 = 10

CACHES = {
    "default": {
        "BACKEND":  "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "fuel-route-cache",
    }
}
```

- [ ] **Step 6: Create `fuel_route/urls.py`**

```python
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('routes.urls')),
]
```

- [ ] **Step 7: Create `fuel_route/wsgi.py`**

```python
import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'fuel_route.settings')
application = get_wsgi_application()
```

- [ ] **Step 8: Verify Django recognizes project**

```bash
python manage.py check
```

Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 9: Commit**

```bash
git init
git add manage.py requirements.txt fuel_route/
git commit -m "feat: scaffold Django 5.2 project with FuelRoute settings"
```

---

### Task 2: FuelStation Model

**Files:**
- Create: `routes/__init__.py`
- Create: `routes/apps.py`
- Create: `routes/models.py`
- Create: `routes/admin.py`
- Create: `routes/migrations/__init__.py`

- [ ] **Step 1: Create `routes/__init__.py`** (empty)

- [ ] **Step 2: Create `routes/apps.py`**

```python
from django.apps import AppConfig


class RoutesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'routes'
```

- [ ] **Step 3: Create `routes/models.py`**

```python
from django.db import models


class FuelStation(models.Model):
    opis_id      = models.IntegerField(db_index=True)
    name         = models.CharField(max_length=200)
    address      = models.CharField(max_length=200)
    city         = models.CharField(max_length=100)
    state        = models.CharField(max_length=10)
    rack_id      = models.IntegerField()
    retail_price = models.DecimalField(max_digits=8, decimal_places=6)
    latitude     = models.FloatField(null=True, blank=True, db_index=True)
    longitude    = models.FloatField(null=True, blank=True, db_index=True)
    geocoded     = models.BooleanField(default=False, db_index=True)

    def __str__(self) -> str:
        return f"{self.name} ({self.city}, {self.state}) - ${self.retail_price}"
```

- [ ] **Step 4: Create `routes/admin.py`**

```python
from django.contrib import admin
from routes.models import FuelStation

admin.site.register(FuelStation)
```

- [ ] **Step 5: Create migration**

```bash
python manage.py makemigrations routes
```

Expected: `Migrations for 'routes': routes/migrations/0001_initial.py`

- [ ] **Step 6: Apply migration**

```bash
python manage.py migrate
```

Expected: All migrations applied including `routes.0001_initial`.

- [ ] **Step 7: Commit**

```bash
git add routes/
git commit -m "feat: add FuelStation model with indexed lat/lon/geocoded fields"
```

---

### Task 3: import_stations Management Command

**Files:**
- Create: `routes/management/__init__.py`
- Create: `routes/management/commands/__init__.py`
- Create: `routes/management/commands/import_stations.py`

- [ ] **Step 1: Create package markers** (both empty)

`routes/management/__init__.py` — empty
`routes/management/commands/__init__.py` — empty

- [ ] **Step 2: Create `routes/management/commands/import_stations.py`**

```python
import csv

from django.core.management.base import BaseCommand, CommandError

from routes.models import FuelStation

US_STATES = {
    'AL', 'AK', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'FL', 'GA',
    'HI', 'ID', 'IL', 'IN', 'IA', 'KS', 'KY', 'LA', 'ME', 'MD',
    'MA', 'MI', 'MN', 'MS', 'MO', 'MT', 'NE', 'NV', 'NH', 'NJ',
    'NM', 'NY', 'NC', 'ND', 'OH', 'OK', 'OR', 'PA', 'RI', 'SC',
    'SD', 'TN', 'TX', 'UT', 'VT', 'VA', 'WA', 'WV', 'WI', 'WY', 'DC',
}


class Command(BaseCommand):
    help = 'Import fuel stations from CSV, deduplicate by OPIS ID (cheapest wins), US-only'

    def add_arguments(self, parser):
        parser.add_argument('--csv', required=True, help='Path to fuel_prices.csv')

    def handle(self, *args, **options):
        csv_path = options['csv']
        best = {}  # opis_id -> dict with cheapest row

        try:
            f = open(csv_path, newline='', encoding='utf-8-sig')
        except FileNotFoundError:
            raise CommandError(f"File not found: {csv_path}")

        with f:
            reader = csv.DictReader(f)
            for row in reader:
                state = row.get('State', '').strip().upper()
                if state not in US_STATES:
                    continue

                try:
                    opis_id = int(float(row['OPIS Truckstop ID']))
                    price   = float(row['Retail Price'])
                    rack_id = int(float(row['Rack ID']))
                except (ValueError, KeyError):
                    continue

                if opis_id not in best or price < best[opis_id]['price']:
                    best[opis_id] = {
                        'opis_id': opis_id,
                        'name':    row.get('Truckstop Name', '').strip(),
                        'address': row.get('Address', '').strip(),
                        'city':    row.get('City', '').strip(),
                        'state':   state,
                        'rack_id': rack_id,
                        'price':   price,
                    }

        self.stdout.write(f'Parsed {len(best)} unique stations. Clearing existing data...')
        FuelStation.objects.all().delete()

        stations = [
            FuelStation(
                opis_id=v['opis_id'],
                name=v['name'],
                address=v['address'],
                city=v['city'],
                state=v['state'],
                rack_id=v['rack_id'],
                retail_price=v['price'],
            )
            for v in best.values()
        ]

        FuelStation.objects.bulk_create(stations, batch_size=500)
        self.stdout.write(self.style.SUCCESS(f'Imported {len(stations)} stations.'))
```

- [ ] **Step 3: Run command (with actual CSV)**

```bash
python manage.py import_stations --csv fuel_prices.csv
```

Expected: `Imported XXXX stations.` with no errors.

- [ ] **Step 4: Verify data**

```bash
python manage.py shell -c "from routes.models import FuelStation; print(FuelStation.objects.count())"
```

Expected: Non-zero integer. Should be ~6000+.

- [ ] **Step 5: Commit**

```bash
git add routes/management/
git commit -m "feat: add import_stations command with dedup and US-only filter"
```

---

### Task 4: geocode_stations Management Command

**Files:**
- Create: `routes/management/commands/geocode_stations.py`

- [ ] **Step 1: Create `routes/management/commands/geocode_stations.py`**

```python
import time

import requests
from django.core.management.base import BaseCommand

from routes.models import FuelStation

_session = requests.Session()
_session.headers.update({'User-Agent': 'FuelRoute/1.0 (geocoder setup)'})


class Command(BaseCommand):
    help = 'Geocode un-geocoded fuel stations via Nominatim at 1 req/sec'

    def add_arguments(self, parser):
        parser.add_argument(
            '--limit', type=int, default=None,
            help='Max number of stations to geocode (for partial/test runs)',
        )

    def handle(self, *args, **options):
        limit = options['limit']
        qs = FuelStation.objects.filter(geocoded=False)
        if limit:
            qs = qs[:limit]

        total = qs.count()
        self.stdout.write(f'Geocoding {total} stations at 1 req/sec...')

        success = 0
        failed  = 0

        for i, station in enumerate(qs):
            query = f"{station.address}, {station.city}, {station.state}, USA"
            try:
                resp = _session.get(
                    'https://nominatim.openstreetmap.org/search',
                    params={
                        'q': query,
                        'countrycodes': 'us',
                        'format': 'json',
                        'limit': 1,
                    },
                    timeout=10,
                )
                resp.raise_for_status()
                data = resp.json()
                if data:
                    station.latitude  = float(data[0]['lat'])
                    station.longitude = float(data[0]['lon'])
                    station.geocoded  = True
                    station.save(update_fields=['latitude', 'longitude', 'geocoded'])
                    success += 1
                else:
                    failed += 1
                    self.stdout.write(f'  NO RESULT [{station.opis_id}] {query}')
            except Exception as exc:
                failed += 1
                self.stdout.write(f'  ERROR [{station.opis_id}] {exc}')

            if (i + 1) % 100 == 0:
                self.stdout.write(f'  Progress: {i + 1}/{total}')

            time.sleep(1.0)

        self.stdout.write(
            self.style.SUCCESS(f'Done. Geocoded: {success}, Failed: {failed}')
        )
```

- [ ] **Step 2: Test with --limit 5**

```bash
python manage.py geocode_stations --limit 5
```

Expected: Geocodes 5 stations, prints progress, `Geocoded: N, Failed: M` at end.

- [ ] **Step 3: Verify geocoded stations**

```bash
python manage.py shell -c "from routes.models import FuelStation; print(FuelStation.objects.filter(geocoded=True).count())"
```

Expected: 5 (or however many --limit was set to).

- [ ] **Step 4: Commit**

```bash
git add routes/management/commands/geocode_stations.py
git commit -m "feat: add geocode_stations command with 1 req/sec Nominatim rate limit"
```

---

### Task 5: Geocoder Service

**Files:**
- Create: `routes/services/__init__.py`
- Create: `routes/services/geocoder.py`
- Create: `tests/__init__.py`
- Create: `tests/test_geocoder.py`

- [ ] **Step 1: Create `routes/services/__init__.py`** (empty)

- [ ] **Step 2: Write failing tests in `tests/__init__.py`** (empty) and `tests/test_geocoder.py`**

```python
from unittest.mock import patch, MagicMock
import django
import os

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'fuel_route.settings')
django.setup()

from django.core.cache import cache
from routes.services.geocoder import _geocode_single, geocode_parallel


def setup_function():
    cache.clear()


def test_geocode_single_returns_lat_lon():
    mock_resp = MagicMock()
    mock_resp.json.return_value = [{'lat': '40.7128', 'lon': '-74.0060'}]
    mock_resp.raise_for_status.return_value = None

    with patch('routes.services.geocoder._session') as mock_session:
        mock_session.get.return_value = mock_resp
        result = _geocode_single('New York, NY')

    assert result == (40.7128, -74.0060)


def test_geocode_single_caches_result():
    mock_resp = MagicMock()
    mock_resp.json.return_value = [{'lat': '34.0522', 'lon': '-118.2437'}]
    mock_resp.raise_for_status.return_value = None

    with patch('routes.services.geocoder._session') as mock_session:
        mock_session.get.return_value = mock_resp
        _geocode_single('Los Angeles, CA')
        _geocode_single('Los Angeles, CA')  # second call
        assert mock_session.get.call_count == 1  # only called once


def test_geocode_single_returns_none_on_empty_response():
    mock_resp = MagicMock()
    mock_resp.json.return_value = []
    mock_resp.raise_for_status.return_value = None

    with patch('routes.services.geocoder._session') as mock_session:
        mock_session.get.return_value = mock_resp
        result = _geocode_single('Nonexistent Place XYZ')

    assert result is None


def test_geocode_parallel_returns_both():
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.side_effect = [
        [{'lat': '40.7128', 'lon': '-74.0060'}],
        [{'lat': '34.0522', 'lon': '-118.2437'}],
    ]

    with patch('routes.services.geocoder._session') as mock_session:
        mock_session.get.return_value = mock_resp
        start, end = geocode_parallel('New York, NY', 'Los Angeles, CA')

    assert start is not None
    assert end is not None
```

- [ ] **Step 3: Run tests — verify they fail**

```bash
python -m pytest tests/test_geocoder.py -v
```

Expected: `ModuleNotFoundError` or `ImportError` — geocoder doesn't exist yet.

- [ ] **Step 4: Create `routes/services/geocoder.py`**

```python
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
```

- [ ] **Step 5: Run tests — verify they pass**

```bash
python -m pytest tests/test_geocoder.py -v
```

Expected: 4 tests PASSED.

- [ ] **Step 6: Commit**

```bash
git add routes/services/ tests/
git commit -m "feat: add geocoder service with cache and parallel geocoding"
```

---

### Task 6: Router Service

**Files:**
- Create: `routes/services/router.py`

- [ ] **Step 1: Create `routes/services/router.py`**

```python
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
```

- [ ] **Step 2: Smoke-test manually**

```bash
python manage.py shell -c "
from routes.services.router import get_route
r = get_route(40.7128, -74.0060, 34.0522, -118.2437)
print('Distance miles:', r['distance_meters'] * 0.000621371)
print('Polyline points:', len(r['polyline']))
"
```

Expected: Distance ~2800 miles, polyline has 100+ points.

- [ ] **Step 3: Commit**

```bash
git add routes/services/router.py
git commit -m "feat: add OSRM router service (single call per request)"
```

---

### Task 7: Fuel Planner Service

**Files:**
- Create: `routes/services/fuel_planner.py`
- Create: `tests/test_fuel_planner.py`

- [ ] **Step 1: Write failing tests in `tests/test_fuel_planner.py`**

```python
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
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
python -m pytest tests/test_fuel_planner.py -v
```

Expected: `ImportError` — fuel_planner doesn't exist yet.

- [ ] **Step 3: Create `routes/services/fuel_planner.py`**

```python
import math
from typing import Any, Dict, List, Optional

from django.conf import settings

from routes.models import FuelStation


def _haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 3958.8  # Earth radius miles
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _meters_to_miles(meters: float) -> float:
    return meters * 0.000621371


def _find_cheapest_station(
    lat: float, lon: float, radius_miles: float
) -> Optional[FuelStation]:
    """Bounding-box SQL filter then haversine confirm in Python."""
    deg_lat = radius_miles / 69.0
    # longitude degree width shrinks toward poles
    deg_lon = radius_miles / (69.0 * math.cos(math.radians(lat))) if lat != 90 else radius_miles

    candidates = FuelStation.objects.filter(
        geocoded=True,
        latitude__gte=lat - deg_lat,
        latitude__lte=lat + deg_lat,
        longitude__gte=lon - deg_lon,
        longitude__lte=lon + deg_lon,
    ).order_by('retail_price')

    for station in candidates:
        dist = _haversine_miles(lat, lon, station.latitude, station.longitude)
        if dist <= radius_miles:
            return station  # cheapest that fits — ordered by price already

    return None


def plan_fuel_stops(
    polyline: List[Dict[str, float]],
    total_distance_meters: float,
) -> List[Dict[str, Any]]:
    """
    Walk the polyline, triggering a fuel stop search every REFUEL_TRIGGER_MILES.
    Returns list of stop dicts matching the API response schema.
    """
    trigger_miles = settings.REFUEL_TRIGGER_MILES
    radius_miles  = settings.STATION_SEARCH_RADIUS_MILES
    mpg           = settings.VEHICLE_MPG

    stops: List[Dict[str, Any]] = []
    cumulative_miles = 0.0
    last_stop_mile   = 0.0
    next_trigger     = float(trigger_miles)

    for i in range(1, len(polyline)):
        prev = polyline[i - 1]
        curr = polyline[i]
        seg_miles = _haversine_miles(prev['lat'], prev['lon'], curr['lat'], curr['lon'])
        cumulative_miles += seg_miles

        if cumulative_miles >= next_trigger:
            station = _find_cheapest_station(curr['lat'], curr['lon'], radius_miles)
            if station:
                leg_miles   = cumulative_miles - last_stop_mile
                gallons     = round(leg_miles / mpg, 4)
                leg_cost    = round(float(station.retail_price) * gallons, 2)

                stops.append({
                    'name':             station.name,
                    'address':          station.address,
                    'city':             station.city,
                    'state':            station.state,
                    'price_per_gallon': float(station.retail_price),
                    'latitude':         station.latitude,
                    'longitude':        station.longitude,
                    'at_route_mile':    round(cumulative_miles, 2),
                    'gallons_purchased': gallons,
                    'leg_cost_usd':     leg_cost,
                })
                last_stop_mile = cumulative_miles

            # advance trigger whether or not we found a station
            next_trigger = cumulative_miles + trigger_miles

    return stops
```

- [ ] **Step 4: Run tests — verify they pass**

```bash
python -m pytest tests/test_fuel_planner.py -v
```

Expected: 4 tests PASSED.

- [ ] **Step 5: Commit**

```bash
git add routes/services/fuel_planner.py tests/test_fuel_planner.py
git commit -m "feat: add fuel planner service with bounding-box SQL + haversine stop selection"
```

---

### Task 8: API View

**Files:**
- Create: `routes/views.py`
- Create: `routes/urls.py`
- Create: `tests/test_api.py`

- [ ] **Step 1: Create `routes/urls.py`**

```python
from django.urls import path
from routes.views import IndexView, RouteView

urlpatterns = [
    path('', IndexView.as_view(), name='index'),
    path('api/route/', RouteView.as_view(), name='route'),
]
```

- [ ] **Step 2: Write failing tests in `tests/test_api.py`**

```python
import json
import os
from unittest.mock import patch

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'fuel_route.settings')

import django
django.setup()

from django.test import TestCase, Client


class RouteAPITest(TestCase):
    def setUp(self):
        self.client = Client()

    def test_missing_start_returns_400(self):
        resp = self.client.post(
            '/api/route/',
            data=json.dumps({'end': 'Los Angeles, CA'}),
            content_type='application/json',
        )
        assert resp.status_code == 400

    def test_missing_end_returns_400(self):
        resp = self.client.post(
            '/api/route/',
            data=json.dumps({'start': 'New York, NY'}),
            content_type='application/json',
        )
        assert resp.status_code == 400

    @patch('routes.views.geocode_parallel')
    def test_bad_geocode_returns_400(self, mock_geo):
        mock_geo.return_value = (None, None)
        resp = self.client.post(
            '/api/route/',
            data=json.dumps({'start': 'Nowhere', 'end': 'Also Nowhere'}),
            content_type='application/json',
        )
        assert resp.status_code == 400

    @patch('routes.views.plan_fuel_stops')
    @patch('routes.views.get_route')
    @patch('routes.views.geocode_parallel')
    def test_successful_route_shape(self, mock_geo, mock_osrm, mock_plan):
        mock_geo.return_value = ((40.7128, -74.006), (34.0522, -118.2437))
        mock_osrm.return_value = {
            'distance_meters': 4490000,
            'duration_seconds': 144000,
            'polyline': [{'lat': 40.7, 'lon': -74.0}, {'lat': 34.0, 'lon': -118.0}],
        }
        mock_plan.return_value = [
            {
                'name': 'TEST STOP', 'address': '1 Main St', 'city': 'Tulsa',
                'state': 'OK', 'price_per_gallon': 3.099,
                'latitude': 36.1, 'longitude': -95.9,
                'at_route_mile': 402.0, 'gallons_purchased': 40.0,
                'leg_cost_usd': 123.96,
            }
        ]

        resp = self.client.post(
            '/api/route/',
            data=json.dumps({'start': 'New York, NY', 'end': 'Los Angeles, CA'}),
            content_type='application/json',
        )
        assert resp.status_code == 200
        data = resp.json()
        assert 'start' in data
        assert 'end' in data
        assert 'route_summary' in data
        assert 'fuel_stops' in data
        assert 'route_geometry' in data
        assert data['route_summary']['fuel_stops_count'] == 1
        assert data['fuel_stops'][0]['name'] == 'TEST STOP'
```

- [ ] **Step 3: Run tests — verify they fail**

```bash
python -m pytest tests/test_api.py -v
```

Expected: `ImportError` — views.py doesn't exist yet.

- [ ] **Step 4: Create `routes/views.py`**

```python
from typing import Any, Dict

from django.conf import settings
from django.views.generic import TemplateView
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from routes.services.fuel_planner import _meters_to_miles, plan_fuel_stops
from routes.services.geocoder import geocode_parallel
from routes.services.router import get_route


class IndexView(TemplateView):
    template_name = 'routes/index.html'


class RouteView(APIView):
    def post(self, request: Request) -> Response:
        start_str = (request.data.get('start') or '').strip()
        end_str   = (request.data.get('end')   or '').strip()

        if not start_str:
            return Response({'error': 'start is required'}, status=status.HTTP_400_BAD_REQUEST)
        if not end_str:
            return Response({'error': 'end is required'}, status=status.HTTP_400_BAD_REQUEST)

        start_coords, end_coords = geocode_parallel(start_str, end_str)

        if start_coords is None:
            return Response(
                {'error': f'Could not geocode start location: {start_str}'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if end_coords is None:
            return Response(
                {'error': f'Could not geocode end location: {end_str}'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        start_lat, start_lon = start_coords
        end_lat, end_lon     = end_coords

        try:
            route_data = get_route(start_lat, start_lon, end_lat, end_lon)
        except Exception as exc:
            return Response(
                {'error': f'Routing failed: {exc}'},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        polyline         = route_data['polyline']
        total_meters     = route_data['distance_meters']
        total_miles      = _meters_to_miles(total_meters)
        duration_minutes = int(route_data['duration_seconds'] / 60)

        fuel_stops   = plan_fuel_stops(polyline, total_meters)
        total_gallons = round(total_miles / settings.VEHICLE_MPG, 4)
        total_cost   = round(sum(s['leg_cost_usd'] for s in fuel_stops), 2)

        return Response({
            'start': {'address': start_str, 'lat': start_lat, 'lon': start_lon},
            'end':   {'address': end_str,   'lat': end_lat,   'lon': end_lon},
            'route_summary': {
                'total_distance_miles':     round(total_miles, 2),
                'estimated_drive_time_minutes': duration_minutes,
                'total_gallons_needed':     total_gallons,
                'total_fuel_cost_usd':      total_cost,
                'fuel_stops_count':         len(fuel_stops),
                'vehicle_max_range_miles':  settings.VEHICLE_MAX_RANGE_MILES,
                'vehicle_mpg':              settings.VEHICLE_MPG,
            },
            'fuel_stops':     fuel_stops,
            'route_geometry': polyline,
        })
```

- [ ] **Step 5: Run tests — verify they pass**

```bash
python -m pytest tests/test_api.py -v
```

Expected: 4 tests PASSED.

- [ ] **Step 6: Commit**

```bash
git add routes/views.py routes/urls.py tests/test_api.py
git commit -m "feat: add RouteView API and IndexView with full response shape"
```

---

### Task 9: Frontend Template

**Files:**
- Create: `routes/templates/routes/index.html`

- [ ] **Step 1: Create `routes/templates/routes/index.html`**

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>FuelRoute — Optimized Road Trip Planner</title>

  <!-- Leaflet CSS -->
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />

  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

    :root {
      --bg:       #1a1a2e;
      --surface:  #16213e;
      --card:     #0f3460;
      --accent:   #e94560;
      --text:     #e0e0e0;
      --muted:    #a0a0b0;
      --border:   #2a2a4a;
      --orange:   #f97316;
    }

    body { background: var(--bg); color: var(--text); font-family: system-ui, sans-serif; height: 100vh; display: flex; flex-direction: column; overflow: hidden; }

    /* ── Header ── */
    header {
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 12px 20px;
      display: flex;
      align-items: center;
      gap: 16px;
      flex-shrink: 0;
      z-index: 1000;
    }
    header h1 { font-size: 1.2rem; font-weight: 700; color: var(--accent); white-space: nowrap; }
    header .inputs { display: flex; gap: 10px; flex: 1; }
    header input {
      flex: 1;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 6px;
      color: var(--text);
      padding: 8px 12px;
      font-size: 0.9rem;
      outline: none;
    }
    header input:focus { border-color: var(--accent); }
    header input::placeholder { color: var(--muted); }
    #plan-btn {
      background: var(--accent);
      color: #fff;
      border: none;
      border-radius: 6px;
      padding: 8px 20px;
      font-size: 0.9rem;
      font-weight: 600;
      cursor: pointer;
      white-space: nowrap;
      transition: opacity 0.15s;
    }
    #plan-btn:disabled { opacity: 0.5; cursor: not-allowed; }

    /* ── Main layout ── */
    .main { display: flex; flex: 1; overflow: hidden; }

    /* ── Sidebar ── */
    #sidebar {
      width: 320px;
      background: var(--surface);
      border-right: 1px solid var(--border);
      overflow-y: auto;
      flex-shrink: 0;
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    #sidebar-placeholder { color: var(--muted); font-size: 0.85rem; text-align: center; margin-top: 40px; }

    .summary-box {
      background: var(--card);
      border-radius: 8px;
      padding: 14px;
    }
    .summary-box h2 { font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); margin-bottom: 10px; }
    .stat-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
    .stat { display: flex; flex-direction: column; }
    .stat .label { font-size: 0.72rem; color: var(--muted); }
    .stat .value { font-size: 1.1rem; font-weight: 700; color: var(--text); }
    .stat .value.highlight { color: var(--accent); }

    .stops-heading { font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); }

    .stop-card {
      background: var(--card);
      border-radius: 8px;
      padding: 12px;
      cursor: pointer;
      border: 1px solid transparent;
      transition: border-color 0.15s;
    }
    .stop-card:hover { border-color: var(--orange); }
    .stop-card.active { border-color: var(--orange); }

    .stop-header { display: flex; align-items: flex-start; gap: 10px; margin-bottom: 8px; }
    .stop-num {
      width: 24px; height: 24px; border-radius: 50%;
      background: var(--orange); color: #fff;
      font-size: 0.75rem; font-weight: 700;
      display: flex; align-items: center; justify-content: center;
      flex-shrink: 0;
    }
    .stop-name { font-size: 0.85rem; font-weight: 600; line-height: 1.3; }
    .stop-location { font-size: 0.75rem; color: var(--muted); }

    .stop-stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; }
    .stop-stat .sl { font-size: 0.68rem; color: var(--muted); }
    .stop-stat .sv { font-size: 0.85rem; font-weight: 600; }

    /* ── Map ── */
    #map { flex: 1; }

    /* ── Spinner overlay ── */
    #spinner {
      display: none;
      position: fixed; inset: 0;
      background: rgba(0,0,0,0.6);
      z-index: 9999;
      align-items: center;
      justify-content: center;
      flex-direction: column;
      gap: 16px;
    }
    #spinner.active { display: flex; }
    .spin-ring {
      width: 52px; height: 52px;
      border: 4px solid rgba(255,255,255,0.15);
      border-top-color: var(--accent);
      border-radius: 50%;
      animation: spin 0.8s linear infinite;
    }
    @keyframes spin { to { transform: rotate(360deg); } }
    #spinner p { color: #fff; font-size: 0.9rem; }

    /* ── Error toast ── */
    #error-box {
      display: none;
      background: #7f1d1d;
      color: #fca5a5;
      border: 1px solid #b91c1c;
      border-radius: 6px;
      padding: 10px 14px;
      font-size: 0.85rem;
    }
    #error-box.active { display: block; }
  </style>
</head>
<body>

<header>
  <h1>⛽ FuelRoute</h1>
  <div class="inputs">
    <input id="start-input" type="text" placeholder="Start — e.g. New York, NY" />
    <input id="end-input"   type="text" placeholder="End — e.g. Los Angeles, CA" />
  </div>
  <button id="plan-btn">Plan Route</button>
</header>

<div class="main">
  <div id="sidebar">
    <div id="error-box"></div>
    <div id="sidebar-placeholder">Enter start and end locations, then click Plan Route.</div>
    <div id="sidebar-content" style="display:none; flex-direction:column; gap:12px;"></div>
  </div>
  <div id="map"></div>
</div>

<div id="spinner">
  <div class="spin-ring"></div>
  <p>Planning your route…</p>
</div>

<!-- Leaflet JS -->
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>

<script>
  // ── Map init ──
  const map = L.map('map', { zoomControl: true }).setView([39.5, -98.35], 4);

  L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
    attribution: '© OpenStreetMap contributors © CARTO',
    subdomains: 'abcd',
    maxZoom: 19,
  }).addTo(map);

  // ── Layer groups ──
  let routeLayer    = null;
  let markerGroup   = L.layerGroup().addTo(map);
  let stopMarkers   = [];   // indexed for sidebar click
  let activeCard    = null;

  // ── Custom icons ──
  function endpointIcon(label) {
    return L.divIcon({
      className: '',
      html: `<div style="
        background:#2563eb; color:#fff; font-weight:700; font-size:13px;
        width:28px; height:28px; border-radius:50%; display:flex;
        align-items:center; justify-content:center;
        border:2px solid #fff; box-shadow:0 2px 6px rgba(0,0,0,0.5);">${label}</div>`,
      iconSize: [28, 28],
      iconAnchor: [14, 14],
    });
  }

  function stopIcon(num) {
    return L.divIcon({
      className: '',
      html: `<div style="
        position:relative; width:28px; height:36px;">
        <svg viewBox="0 0 28 36" width="28" height="36" xmlns="http://www.w3.org/2000/svg">
          <path d="M14 0C6.268 0 0 6.268 0 14c0 9.333 14 22 14 22S28 23.333 28 14C28 6.268 21.732 0 14 0z" fill="#f97316"/>
          <circle cx="14" cy="14" r="9" fill="#fff"/>
        </svg>
        <span style="
          position:absolute; top:5px; left:50%; transform:translateX(-50%);
          font-size:11px; font-weight:700; color:#f97316;">${num}</span>
      </div>`,
      iconSize: [28, 36],
      iconAnchor: [14, 36],
      popupAnchor: [0, -36],
    });
  }

  // ── DOM refs ──
  const planBtn        = document.getElementById('plan-btn');
  const startInput     = document.getElementById('start-input');
  const endInput       = document.getElementById('end-input');
  const spinner        = document.getElementById('spinner');
  const errorBox       = document.getElementById('error-box');
  const placeholder    = document.getElementById('sidebar-placeholder');
  const sidebarContent = document.getElementById('sidebar-content');

  function showError(msg) {
    errorBox.textContent = msg;
    errorBox.classList.add('active');
  }
  function clearError() {
    errorBox.textContent = '';
    errorBox.classList.remove('active');
  }

  function clearMap() {
    if (routeLayer) { map.removeLayer(routeLayer); routeLayer = null; }
    markerGroup.clearLayers();
    stopMarkers = [];
    activeCard  = null;
  }

  function formatMoney(n) { return '$' + n.toFixed(2); }
  function formatMiles(n) { return n.toFixed(1) + ' mi'; }

  // ── Render sidebar + map from API response ──
  function renderResult(data) {
    clearMap();
    clearError();

    // Route polyline
    const latlngs = data.route_geometry.map(p => [p.lat, p.lon]);
    routeLayer = L.polyline(latlngs, { color: '#3b82f6', weight: 4, opacity: 0.8 }).addTo(map);

    // Start / End markers
    L.marker([data.start.lat, data.start.lon], { icon: endpointIcon('A') })
      .bindPopup(`<b>Start</b><br>${data.start.address}`)
      .addTo(markerGroup);
    L.marker([data.end.lat, data.end.lon], { icon: endpointIcon('B') })
      .bindPopup(`<b>End</b><br>${data.end.address}`)
      .addTo(markerGroup);

    // Fuel stop markers
    data.fuel_stops.forEach((stop, i) => {
      const marker = L.marker([stop.latitude, stop.longitude], { icon: stopIcon(i + 1) })
        .bindPopup(`
          <b>${stop.name}</b><br>
          ${stop.city}, ${stop.state}<br>
          $${stop.price_per_gallon.toFixed(3)}/gal &bull; ${stop.gallons_purchased.toFixed(1)} gal<br>
          Leg cost: ${formatMoney(stop.leg_cost_usd)}
        `)
        .addTo(markerGroup);
      stopMarkers.push(marker);
    });

    map.fitBounds(routeLayer.getBounds(), { padding: [40, 40] });

    // Sidebar summary
    const s = data.route_summary;
    const hours   = Math.floor(s.estimated_drive_time_minutes / 60);
    const minutes = s.estimated_drive_time_minutes % 60;
    const driveTime = hours > 0 ? `${hours}h ${minutes}m` : `${minutes}m`;

    sidebarContent.innerHTML = '';

    const summaryBox = document.createElement('div');
    summaryBox.className = 'summary-box';
    summaryBox.innerHTML = `
      <h2>Route Summary</h2>
      <div class="stat-grid">
        <div class="stat"><span class="label">Distance</span><span class="value">${formatMiles(s.total_distance_miles)}</span></div>
        <div class="stat"><span class="label">Drive Time</span><span class="value">${driveTime}</span></div>
        <div class="stat"><span class="label">Total Cost</span><span class="value highlight">${formatMoney(s.total_fuel_cost_usd)}</span></div>
        <div class="stat"><span class="label">Gallons</span><span class="value">${s.total_gallons_needed.toFixed(1)}</span></div>
        <div class="stat"><span class="label">Fuel Stops</span><span class="value">${s.fuel_stops_count}</span></div>
        <div class="stat"><span class="label">MPG</span><span class="value">${s.vehicle_mpg}</span></div>
      </div>
    `;
    sidebarContent.appendChild(summaryBox);

    if (data.fuel_stops.length > 0) {
      const heading = document.createElement('div');
      heading.className = 'stops-heading';
      heading.textContent = 'Fuel Stops';
      sidebarContent.appendChild(heading);
    }

    data.fuel_stops.forEach((stop, i) => {
      const card = document.createElement('div');
      card.className = 'stop-card';
      card.innerHTML = `
        <div class="stop-header">
          <div class="stop-num">${i + 1}</div>
          <div>
            <div class="stop-name">${stop.name}</div>
            <div class="stop-location">${stop.city}, ${stop.state} &bull; Mile ${stop.at_route_mile.toFixed(0)}</div>
          </div>
        </div>
        <div class="stop-stats">
          <div class="stop-stat"><div class="sl">Price/gal</div><div class="sv">$${stop.price_per_gallon.toFixed(3)}</div></div>
          <div class="stop-stat"><div class="sl">Gallons</div><div class="sv">${stop.gallons_purchased.toFixed(1)}</div></div>
          <div class="stop-stat"><div class="sl">Leg Cost</div><div class="sv">${formatMoney(stop.leg_cost_usd)}</div></div>
        </div>
      `;

      card.addEventListener('click', () => {
        if (activeCard) activeCard.classList.remove('active');
        card.classList.add('active');
        activeCard = card;
        map.panTo([stop.latitude, stop.longitude]);
        stopMarkers[i].openPopup();
      });

      sidebarContent.appendChild(card);
    });

    placeholder.style.display    = 'none';
    sidebarContent.style.display = 'flex';
  }

  // ── Plan Route button ──
  planBtn.addEventListener('click', async () => {
    const start = startInput.value.trim();
    const end   = endInput.value.trim();
    if (!start || !end) { showError('Enter both start and end locations.'); return; }

    clearError();
    planBtn.disabled = true;
    spinner.classList.add('active');

    try {
      const resp = await fetch('/api/route/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
        body: JSON.stringify({ start, end }),
      });
      const data = await resp.json();
      if (!resp.ok) { showError(data.error || `Error ${resp.status}`); return; }
      renderResult(data);
    } catch (err) {
      showError('Network error. Is the server running?');
    } finally {
      planBtn.disabled = false;
      spinner.classList.remove('active');
    }
  });

  // Allow Enter key to trigger
  [startInput, endInput].forEach(el => {
    el.addEventListener('keydown', e => { if (e.key === 'Enter') planBtn.click(); });
  });

  // ── CSRF helper ──
  function getCookie(name) {
    const v = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
    return v ? v.pop() : '';
  }
</script>

</body>
</html>
```

- [ ] **Step 2: Verify template is found**

```bash
python manage.py check
```

Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 3: Commit**

```bash
git add routes/templates/
git commit -m "feat: add dark-themed Leaflet SPA with sidebar, stop cards, and spinner"
```

---

### Task 10: End-to-End Verification

**Files:** None — verification only.

- [ ] **Step 1: Run all tests**

```bash
python -m pytest tests/ -v
```

Expected: All tests PASSED, 0 failures.

- [ ] **Step 2: Start server**

```bash
python manage.py runserver
```

Expected: `Starting development server at http://127.0.0.1:8000/`

- [ ] **Step 3: Open browser**

Navigate to `http://127.0.0.1:8000`. Verify:
- Dark UI loads with map
- Header shows Start/End inputs and Plan Route button
- CartoDB Dark Matter tiles load

- [ ] **Step 4: Test a route**

Enter `New York, NY` and `Los Angeles, CA`, click Plan Route. Verify:
- Spinner appears then disappears
- Blue route line drawn on map
- A/B markers at endpoints
- Numbered orange stop markers along route
- Left sidebar shows route summary stats and stop cards
- Clicking a stop card pans map and opens popup

- [ ] **Step 5: Test API directly**

```bash
curl -s -X POST http://127.0.0.1:8000/api/route/ \
  -H "Content-Type: application/json" \
  -d '{"start": "Chicago, IL", "end": "Dallas, TX"}' | python -m json.tool
```

Expected: Valid JSON with `start`, `end`, `route_summary`, `fuel_stops`, `route_geometry` keys.

- [ ] **Step 6: Final commit**

```bash
git add .
git commit -m "feat: FuelRoute complete — route planning API and Leaflet SPA"
```
