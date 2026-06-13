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
