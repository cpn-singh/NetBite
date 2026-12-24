from __future__ import annotations

import math
from typing import Optional

from comparator.models import LocationZone


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return 2 * r * math.asin(math.sqrt(a))


def find_nearest_zone(lat: float, lon: float) -> Optional[LocationZone]:
    """Return the nearest LocationZone to the provided GPS coordinates."""
    zones = list(LocationZone.objects.all())
    if not zones:
        return None
    return min(
        zones,
        key=lambda z: _haversine_km(lat, lon, float(z.latitude), float(z.longitude)),
    )
