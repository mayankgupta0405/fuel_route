import time
from typing import Optional, Tuple

import requests
from django.core.management.base import BaseCommand
from routes.models import FuelStation
from uszipcode import SearchEngine

_session = requests.Session()
_session.headers.update({"User-Agent": "FuelRoute/1.0 (geocoder setup)"})

_search = SearchEngine()


def _lookup_city(city: str, state: str) -> Optional[Tuple[float, float]]:
    """Look up city centroid from embedded uszipcode database. No API call."""
    results = _search.by_city_and_state(city, state, returns=1)
    if results:
        r = results[0]
        if r.lat and r.lng:
            return (float(r.lat), float(r.lng))
    return None


def _lookup_nominatim(city: str, state: str) -> Optional[Tuple[float, float]]:
    """Fallback: Nominatim API (rate-limited, 1 req/sec)."""
    query = f"{city}, {state}, USA"
    try:
        resp = _session.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": query, "countrycodes": "us", "format": "json", "limit": 1},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        if data:
            return (float(data[0]["lat"]), float(data[0]["lon"]))
    except Exception:
        pass
    time.sleep(1.0)
    return None


class Command(BaseCommand):
    help = "Geocode fuel stations using offline city lookup (uszipcode) with Nominatim fallback"

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=None,
            help="Max number of stations to geocode (for partial/test runs)",
        )

    def handle(self, *args, **options):
        limit = options["limit"]
        qs = FuelStation.objects.filter(geocoded=False)
        if limit:
            qs = qs[:limit]

        total = qs.count()
        self.stdout.write(f"Geocoding {total} stations (offline city lookup + Nominatim fallback)...")

        success = 0
        failed = 0
        used_nominatim = 0

        for i, station in enumerate(qs):
            coords = _lookup_city(station.city, station.state)

            if coords is None:
                coords = _lookup_nominatim(station.city, station.state)
                if coords:
                    used_nominatim += 1

            if coords:
                station.latitude = coords[0]
                station.longitude = coords[1]
                station.geocoded = True
                station.save(update_fields=["latitude", "longitude", "geocoded"])
                success += 1
            else:
                failed += 1
                self.stdout.write(f"  NO RESULT [{station.opis_id}] {station.city}, {station.state}")

            if (i + 1) % 500 == 0:
                self.stdout.write(f"  Progress: {i + 1}/{total}")

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Geocoded: {success}, Failed: {failed} "
                f"(offline: {success - used_nominatim}, nominatim fallback: {used_nominatim})"
            )
        )
