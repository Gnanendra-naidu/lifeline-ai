"""Google Maps Routes API v2 & deep-link corridor service."""

from __future__ import annotations

import math
import os
from urllib.parse import urlencode

import httpx

from app.models.schemas import Coordinates

GOOGLE_ROUTES_ENDPOINT = "https://routes.googleapis.com/directions/v2:computeRoutes"


def haversine_km(origin: Coordinates, destination: Coordinates) -> float:
    """Compute great-circle distance in kilometers between two coordinates."""
    earth_radius_km = 6371.0
    lat1 = math.radians(origin.lat)
    lat2 = math.radians(destination.lat)
    dlat = math.radians(destination.lat - origin.lat)
    dlon = math.radians(destination.lon - origin.lon)

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(earth_radius_km * c, 2)


def build_google_maps_directions_url(
    origin: Coordinates,
    destination: Coordinates,
    transport_mode: str = "ROAD",
) -> str:
    """Construct a Google Maps Directions URL for human dispatchers and telemetry links."""
    travel_mode = "driving" if transport_mode in {"ROAD", "AMPHIBIOUS"} else "driving"
    params = {
        "api": "1",
        "origin": f"{origin.lat:.5f},{origin.lon:.5f}",
        "destination": f"{destination.lat:.5f},{destination.lon:.5f}",
        "travelmode": travel_mode,
    }
    return f"https://www.google.com/maps/dir/?{urlencode(params)}"


def compute_google_route_metrics(
    origin: Coordinates,
    destination: Coordinates,
    timeout_s: float = 2.5,
) -> tuple[float, int] | None:
    """Query Google Routes API v2 when GOOGLE_MAPS_API_KEY is configured.

    Returns ``(distance_km, eta_minutes)`` or ``None`` if unconfigured/unavailable.
    """
    api_key = os.getenv("GOOGLE_MAPS_API_KEY")
    if not api_key:
        return None

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "routes.duration,routes.distanceMeters",
    }
    body = {
        "origin": {
            "location": {"latLng": {"latitude": origin.lat, "longitude": origin.lon}}
        },
        "destination": {
            "location": {
                "latLng": {"latitude": destination.lat, "longitude": destination.lon}
            }
        },
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_AWARE",
    }

    try:
        with httpx.Client(timeout=timeout_s) as client:
            resp = client.post(GOOGLE_ROUTES_ENDPOINT, headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()
        routes = data.get("routes") or []
        if not routes:
            return None
        route = routes[0]
        distance_meters = float(route.get("distanceMeters", 0))
        duration_str = str(route.get("duration", "0s")).rstrip("s")
        duration_sec = float(duration_str)
        if distance_meters <= 0 or duration_sec <= 0:
            return None
        return round(distance_meters / 1000.0, 1), max(1, round(duration_sec / 60.0))
    except Exception:
        return None
