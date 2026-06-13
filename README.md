# FuelRoute

Fuel-cost-optimized road trip planner for the US. Enter a start and end location — get an interactive map with the cheapest fuel stops along your route and a full cost breakdown.

## How It Works

- Finds optimal fuel stops every 400 miles (500-mile tank range, 100-mile buffer)
- Selects the cheapest station within 30 miles of the route at each stop
- Vehicle: 10 MPG
- Fuel prices from local CSV data (OPIS truckstop pricing)
- Routing via OSRM (free, no API key)
- Geocoding via offline city database (no API key, no rate limits)

## Requirements

- Python 3.10
- pip

## Setup

### 1. Clone the repo

```bash
git clone <repo-url>
cd fuel_route
```

### 2. Create and activate a virtual environment

```bash
python3.10 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

> Note: `uszipcode` will download a ~9MB city database on first use. This is a one-time download.

### 4. Add the fuel prices CSV

Place your `fuel_prices.csv` file in the `app/` directory (alongside `manage.py`).

Expected CSV columns:
```
OPIS Truckstop ID, Truckstop Name, Address, City, State, Rack ID, Retail Price
```

### 5. Run data setup

```bash
cd app
python manage.py migrate
python manage.py import_stations --csv fuel_prices.csv
python manage.py geocode_stations
```

`geocode_stations` uses an offline city database — geocodes all ~6,600 stations in under a minute, no API key needed.

### 6. Start the server

```bash
python manage.py runserver
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000)

## Usage

Enter any US city or address in the **Start** and **End** fields and click **Plan Route**.

Example routes:
- `New York` → `Los Angeles`
- `Seattle` → `Washington DC`
- `Chicago, IL` → `Miami, FL`

The map shows:
- Blue **A/B** markers for start and end
- Numbered **orange** markers for each fuel stop
- Left sidebar with route summary and per-stop cost breakdown
- Click any stop card to pan the map to that station

## API

**POST** `/api/route/`

```json
{
  "start": "New York, NY",
  "end": "Los Angeles, CA"
}
```

Response includes `route_summary`, `fuel_stops`, and `route_geometry`.

## Configuration

All tunable constants are in `app/fuel_route/settings.py`:

```python
VEHICLE_MAX_RANGE_MILES     = 500
REFUEL_TRIGGER_MILES        = 400
STATION_SEARCH_RADIUS_MILES = 30
VEHICLE_MPG                 = 10
OSRM_BASE_URL               = 'http://router.project-osrm.org'
```

## Running Tests

```bash
cd app
python -m pytest tests/ -v
```

## Stack

- Python 3.10
- Django 5.2 + Django REST Framework 3.16
- SQLite
- Leaflet.js + CartoDB Dark Matter tiles
- OSRM (routing)
- uszipcode (offline geocoding)
