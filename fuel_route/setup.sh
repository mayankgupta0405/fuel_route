#!/bin/bash
set -e

echo "=== FuelRoute Data Setup ==="

if [ ! -f "data/fuel_prices.csv" ]; then
    echo "ERROR: data/fuel_prices.csv not found."
    echo "Place the CSV file at: $(pwd)/data/fuel_prices.csv"
    exit 1
fi

echo "[1/3] Running migrations..."
python manage.py migrate

echo "[2/3] Importing stations from CSV..."
python manage.py import_stations --csv data/fuel_prices.csv

echo "[3/3] Geocoding stations (1 req/sec — this takes a while)..."
python manage.py geocode_stations

echo ""
echo "=== Setup complete. Run: python manage.py runserver ==="
