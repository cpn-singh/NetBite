from __future__ import annotations

import os
from datetime import timedelta
from typing import Optional

import requests
from django.utils import timezone

from comparator.models import Restaurant
from comparator.services.ai_agent import ai_extract_and_ingest_coupon
from comparator.services.multi_agent_sync import ExtractionAndValidationOrchestrator

_LAST_AUTO_SYNC: Optional[timezone.datetime] = None
AUTO_SYNC_INTERVAL = timedelta(hours=6)

# Built-in chain promo banner feed (used when OFFER_FEED_URL is not configured)
DEFAULT_LIVE_BANNER_FEED = [
    {
        "app_name": "ZOMATO",
        "restaurant_name": "Burger King",
        "raw_text": "Gold Exclusive: Valid only on Chicken Whopper | Flat ₹75 OFF above ₹199 | Use WHOPPER75 via UPI",
        "source_url": "https://www.zomato.com/ncr/restaurants?q=Burger+King",
    },
    {
        "app_name": "SWIGGY",
        "restaurant_name": "Domino's Pizza",
        "raw_text": "Flat ₹120 OFF on orders above ₹299 | Code SAVE120 | Not valid on beverages & desserts",
        "source_url": "https://www.swiggy.com/search?query=Dominos+Pizza",
    },
    {
        "app_name": "MAGICPIN",
        "restaurant_name": "McDonald's",
        "raw_text": "Flat ₹65 OFF on Burgers above ₹189 | Use ONDCBURGER",
        "source_url": "https://magicpin.in/search?q=McDonalds",
    },
    {
        "app_name": "EATSURE",
        "restaurant_name": "Subway",
        "raw_text": "Flat ₹90 OFF on Subs above ₹229 | Use SUBS90",
        "source_url": "https://www.eatsure.com/search?q=Subway",
    },
]


def fetch_offer_feed() -> list[dict]:
    """
    Fetch raw promo banners from OFFER_FEED_URL (JSON list) if configured,
    otherwise return the curated chain banner feed.
    """
    feed_url = os.environ.get("OFFER_FEED_URL", "").strip()
    if feed_url:
        try:
            resp = requests.get(feed_url, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return list(DEFAULT_LIVE_BANNER_FEED)


def run_auto_discovery_sync(force: bool = False) -> dict:
    """
    Automatically run Stage 1 AI Coupon Extraction + Pydantic Validation across
    all configured offer feeds without manual user input.
    """
    global _LAST_AUTO_SYNC
    now = timezone.now()

    if not force and _LAST_AUTO_SYNC is not None and (now - _LAST_AUTO_SYNC) < AUTO_SYNC_INTERVAL:
        return {
            "skipped": True,
            "reason": "Recently synced",
            "last_auto_sync": _LAST_AUTO_SYNC.isoformat(),
        }

    feed = fetch_offer_feed()
    restaurants_by_name = {
        r.name.lower(): r.id for r in Restaurant.objects.all()
    }

    live_count = 0
    staged_count = 0
    errors = 0

    for item in feed:
        app_name = str(item.get("app_name", "")).strip().upper()
        raw_text = str(item.get("raw_text", "")).strip()
        if not app_name or not raw_text:
            continue

        rest_name = str(item.get("restaurant_name", "")).strip().lower()
        rest_id = restaurants_by_name.get(rest_name)
        source_url = str(item.get("source_url", "")).strip()

        try:
            res = ai_extract_and_ingest_coupon(
                app_name=app_name,
                raw_text=raw_text,
                restaurant_id=rest_id,
                source_url=source_url,
            )
            if res.get("routed_to") == "LIVE":
                live_count += 1
            else:
                staged_count += 1
        except Exception:
            errors += 1

    orchestrator = ExtractionAndValidationOrchestrator()
    price_feed_summary = orchestrator.sync_price_feed_if_configured()

    _LAST_AUTO_SYNC = now
    return {
        "skipped": False,
        "processed": len(feed),
        "live_updated": live_count,
        "staged": staged_count,
        "errors": errors,
        "price_feed": price_feed_summary,
        "last_auto_sync": now.isoformat(),
    }
