import csv
from decimal import Decimal, InvalidOperation

from django.core.management.base import BaseCommand, CommandError
from routes.models import FuelStation

US_STATES = {
    "AL",
    "AK",
    "AZ",
    "AR",
    "CA",
    "CO",
    "CT",
    "DE",
    "FL",
    "GA",
    "HI",
    "ID",
    "IL",
    "IN",
    "IA",
    "KS",
    "KY",
    "LA",
    "ME",
    "MD",
    "MA",
    "MI",
    "MN",
    "MS",
    "MO",
    "MT",
    "NE",
    "NV",
    "NH",
    "NJ",
    "NM",
    "NY",
    "NC",
    "ND",
    "OH",
    "OK",
    "OR",
    "PA",
    "RI",
    "SC",
    "SD",
    "TN",
    "TX",
    "UT",
    "VT",
    "VA",
    "WA",
    "WV",
    "WI",
    "WY",
    "DC",
}


class Command(BaseCommand):
    help = "Import fuel stations from CSV, deduplicate by OPIS ID (cheapest wins), US-only"

    def add_arguments(self, parser):
        parser.add_argument("--csv", required=True, help="Path to fuel_prices.csv")

    def handle(self, *args, **options):
        csv_path = options["csv"]
        best = {}  # opis_id -> dict with cheapest row

        try:
            f = open(csv_path, newline="", encoding="utf-8-sig")
        except FileNotFoundError:
            raise CommandError(f"File not found: {csv_path}")

        with f:
            reader = csv.DictReader(f)
            for row in reader:
                state = row.get("State", "").strip().upper()
                if state not in US_STATES:
                    continue

                try:
                    opis_id = int(float(row["OPIS Truckstop ID"]))
                    price = Decimal(row["Retail Price"].strip())
                    rack_id = int(float(row["Rack ID"]))
                except (ValueError, KeyError, InvalidOperation):
                    continue

                if opis_id not in best or price < best[opis_id]["price"]:
                    best[opis_id] = {
                        "opis_id": opis_id,
                        "name": row.get("Truckstop Name", "").strip(),
                        "address": row.get("Address", "").strip(),
                        "city": row.get("City", "").strip(),
                        "state": state,
                        "rack_id": rack_id,
                        "price": price,
                    }

        self.stdout.write(f"Parsed {len(best)} unique stations. Clearing existing data...")
        FuelStation.objects.all().delete()

        stations = [
            FuelStation(
                opis_id=v["opis_id"],
                name=v["name"],
                address=v["address"],
                city=v["city"],
                state=v["state"],
                rack_id=v["rack_id"],
                retail_price=v["price"],
            )
            for v in best.values()
        ]

        FuelStation.objects.bulk_create(stations, batch_size=500)
        self.stdout.write(self.style.SUCCESS(f"Imported {len(stations)} stations."))
