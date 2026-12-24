from __future__ import annotations

import json
import os
from pathlib import Path

import requests

from comparator.models import LocationZone

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class PriceSourceAdapter:
    """
    Pluggable zone-aware price adapter:
    1. External webhook/feed via LOCATION_PRICE_FEED_URL (e.g. Apify/managed menu feed)
    2. Local verified JSON snapshot at comparator/data/<zone.slug>.json
    """

    @classmethod
    def fetch(cls, zone: LocationZone) -> dict:
        feed_url = os.environ.get("LOCATION_PRICE_FEED_URL", "").strip()
        if feed_url:
            try:
                resp = requests.get(
                    feed_url, params={"zone": zone.slug}, timeout=10
                )
                resp.raise_for_status()
                payload = resp.json()
                if isinstance(payload, dict):
                    return payload
            except Exception:
                pass

        snapshot_path = DATA_DIR / f"{zone.slug}.json"
        if snapshot_path.exists():
            with snapshot_path.open("r", encoding="utf-8") as fh:
                return json.load(fh)

        return {"zone_slug": zone.slug, "listings": [], "coupons": []}
