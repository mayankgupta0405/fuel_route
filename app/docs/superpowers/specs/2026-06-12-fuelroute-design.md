# FuelRoute — Design Spec
Date: 2026-06-12

## Overview
Django 5.2 web app: fuel-cost-optimized route planner for US road trips.
User enters start + end location → interactive map with optimal fuel stops + cost breakdown.

## Stack
- Python 3.10, Django 5.2 LTS, Django REST Framework 3.16
- SQLite (dev), requests, whitenoise, django-cors-headers, geopy
- Frontend: Leaflet.js + CartoDB Dark Matter tiles (no API key, no build step)

## Python 3.10 Constraints (strictly enforced)
- No `match` statements
- No `X | Y` union type hints — use `Optional[X]` from `typing`
- No `tuple[x, y]` or `list[x]` lowercase generics — use `Tuple`, `List` from `typing`
- No `tomllib`, `ExceptionGroup`, or stdlib added after 3.10

## Business Rules
- Vehicle max range: 500 miles/tank
- Refuel trigger: every 400 miles (100-mile buffer)
- Vehicle MPG: 10
- Optimal stop: cheapest price/gallon among stations ≤30 miles from route at that point
- Fuel prices: local CSV (`fuel_prices.csv`) — columns: OPIS Truckstop ID, Truckstop Name, Address, City, State, Rack ID, Retail Price
- Deduplication: multiple rows per OPIS ID → keep cheapest price only
- Filter: US states only (exclude Canadian provinces)

## Project Layout
```
fuel_route/                  ← Django project root
├── fuel_route/              ← project package (settings, urls, wsgi)
├── routes/                  ← single Django app
│   ├── models.py            ← FuelStation model
│   ├── views.py             ← RouteView (DRF APIView) + IndexView
│   ├── serializers.py       ← response serializers
│   ├── services/
│   │   ├── geocoder.py      ← Nominatim wrapper, cache layer, ThreadPoolExecutor
│   │   ├── router.py        ← OSRM wrapper, single call, polyline decode
│   │   └── fuel_planner.py  ← bounding-box query + haversine, stop selection
│   ├── management/commands/
│   │   ├── import_stations.py
│   │   └── geocode_stations.py
│   └── templates/routes/index.html  ← full SPA
├── manage.py
├── requirements.txt
└── db.sqlite3               ← gitignored
```

## Django Model
```python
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
```

## External APIs (free, no billing)
- **OSRM** (routing): `http://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}?overview=full&geometries=geojson`
  - ONE call per request — returns full polyline + distance + duration
- **Nominatim** (geocoding): `https://nominatim.openstreetmap.org/search?q={location}&countrycodes=us&format=json&limit=1`
  - Used only for geocoding start/end at request time; stations geocoded offline

## Request-Time Data Flow
```
POST /api/route/  {start, end}
        │
        ├─ geocode start & end IN PARALLEL (ThreadPoolExecutor)
        │   ├─ cache hit → return cached lat/lon (7-day TTL, LocMemCache)
        │   └─ cache miss → Nominatim → cache → return lat/lon
        │
        ├─ OSRM (ONE call) → polyline [lat/lon points] + total_distance + duration
        │
        └─ fuel planner loop (every 400 miles along polyline):
            1. bounding-box SQL filter on indexed lat/lon
            2. haversine confirm ≤30 miles in Python
            3. pick cheapest price_per_gallon
            4. compute gallons_purchased = leg_miles / 10
            5. compute leg_cost = gallons × price
```

## Bounding Box SQL (fast path, never loops all stations)
```
30 miles ≈ 0.435° latitude
lon_delta = 0.435 / cos(lat_radians)

WHERE latitude  BETWEEN {lat - 0.435} AND {lat + 0.435}
  AND longitude BETWEEN {lon - lon_delta} AND {lon + lon_delta}
  AND geocoded = TRUE
```
Then haversine confirmation in Python on the small candidate set.

## API Contract
**POST /api/route/**

Request:
```json
{"start": "New York, NY", "end": "Los Angeles, CA"}
```

Response:
```json
{
  "start": {"address": "...", "lat": 0.0, "lon": 0.0},
  "end": {"address": "...", "lat": 0.0, "lon": 0.0},
  "route_summary": {
    "total_distance_miles": 2791.5,
    "estimated_drive_time_minutes": 2520,
    "total_gallons_needed": 279.15,
    "total_fuel_cost_usd": 868.42,
    "fuel_stops_count": 6,
    "vehicle_max_range_miles": 500,
    "vehicle_mpg": 10
  },
  "fuel_stops": [
    {
      "name": "PILOT TRAVEL CENTER",
      "address": "...",
      "city": "...",
      "state": "...",
      "price_per_gallon": 3.099,
      "latitude": 0.0,
      "longitude": 0.0,
      "at_route_mile": 402.3,
      "gallons_purchased": 40.5,
      "leg_cost_usd": 125.51
    }
  ],
  "route_geometry": [{"lat": 0.0, "lon": 0.0}]
}
```

## Data Setup (one-time, offline)
```bash
python manage.py import_stations --csv <path>
# reads CSV, deduplicates by OPIS ID (cheapest wins), US-only, bulk_create

python manage.py geocode_stations [--limit N]
# geocodes ungeooded stations at 1 req/sec, stores lat/lon, sets geocoded=True
# --limit N for partial/test runs
```

## Performance Requirements
- Geocode start/end in parallel: `ThreadPoolExecutor(max_workers=2)`
- Cache geocode results: 7-day TTL, `LocMemCache`
- Persistent `requests.Session` with connection pooling for all HTTP
- Station search: bounding-box SQL first, haversine in Python — never full table scan

## Settings
```python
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

## Frontend
- Single Django template at `/`
- Dark theme, Leaflet.js, CartoDB Dark Matter tiles
- Top bar: Start input, End input, "Plan Route" button
- Blue A/B markers for start/end; numbered orange teardrop markers for stops
- Left sidebar: route summary stats + per-stop cards
- Click stop card → `map.panTo()` + open popup
- Spinner overlay during API call
- No React, no build step
