from __future__ import annotations

import math
from comparator.models import LocationZone


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlng / 2) ** 2
    )
    return 2 * r * math.asin(math.sqrt(a))


def find_nearest_zone_with_distance(
    lat: float, lng: float
) -> tuple[LocationZone | None, float | None]:
    """Snap GPS coordinates (lat, lng) to the closest LocationZone and return distance in km."""
    zones = list(LocationZone.objects.all())
    if not zones:
        return None, None

    best_zone = min(
        zones,
        key=lambda z: haversine_km(lat, lng, float(z.latitude), float(z.longitude)),
    )
    dist_km = haversine_km(lat, lng, float(best_zone.latitude), float(best_zone.longitude))
    return best_zone, round(dist_km, 2)


def find_nearest_zone(lat: float, lng: float) -> LocationZone | None:
    """Snap GPS coordinates (lat, lng) to the closest LocationZone via Haversine."""
    zone, _ = find_nearest_zone_with_distance(lat, lng)
    return zone
