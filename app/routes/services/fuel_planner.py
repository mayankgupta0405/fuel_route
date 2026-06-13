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
