from __future__ import annotations

import math
from comparator.models import LocationZone


def find_nearest_zone(lat: float, lng: float) -> LocationZone | None:
    """Snap GPS coordinates (lat, lng) to the closest LocationZone via Haversine."""
    zones = list(LocationZone.objects.all())
    if not zones:
        return None

    def haversine(z: LocationZone) -> float:
        r = 6371.0
        dlat = math.radians(float(z.latitude) - lat)
        dlng = math.radians(float(z.longitude) - lng)
        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(math.radians(lat))
            * math.cos(math.radians(float(z.latitude)))
            * math.sin(dlng / 2) ** 2
        )
        return 2 * r * math.asin(math.sqrt(a))

    return min(zones, key=haversine)
