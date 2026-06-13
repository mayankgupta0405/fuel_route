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
