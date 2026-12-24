from __future__ import annotations

import os
import re
from typing import Optional

import requests

from comparator.models import AppListing, Dish
from comparator.services.ai_agent import (
    ai_extract_and_ingest_coupon,
    ai_extract_and_upsert_listing,
)


class WebDiscoveryAgent:
    """
    Helper Agent 1: Polite, sanctioned web fetcher for public listing URLs / feeds.
    Never bypasses CAPTCHAs, Cloudflare/WAF challenges, or login walls.
    """

    ANTI_BOT_MARKERS = (
        "cf-browser-verification",
        "captcha",
        "verify you are human",
        "access denied",
        "enable javascript and cookies",
    )

    def fetch_public_page(self, url: str) -> dict:
        if not url or "example.com" in url:
            return {"status": "SKIPPED", "text": ""}
        try:
            resp = requests.get(
                url,
                headers={"User-Agent": "NetBitePriceComparator/1.0 (+https://netbite.vercel.app)"},
                timeout=5,
            )
            if resp.status_code in (401, 403, 429, 503):
                return {"status": "BLOCKED_BY_SITE", "http_status": resp.status_code, "text": ""}
            resp.raise_for_status()
            body = resp.text[:30000]
            body_l = body.lower()
            if any(marker in body_l for marker in self.ANTI_BOT_MARKERS):
                return {"status": "BLOCKED_BY_SITE", "http_status": resp.status_code, "text": ""}

            # Extract JSON-LD or visible text snippets for ExtractionAgent
            ld_blocks = re.findall(
                r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
                body,
                re.IGNORECASE | re.DOTALL,
            )
            if ld_blocks:
                return {"status": "OK", "text": "\n".join(ld_blocks[:3])[:6000]}

            plain = re.sub(r"<[^>]+>", " ", body)
            plain = re.sub(r"\s+", " ", plain).strip()
            return {"status": "OK", "text": plain[:4000]}
        except requests.RequestException as exc:
            return {"status": "UNREACHABLE", "error": str(exc), "text": ""}


class ExtractionAndValidationOrchestrator:
    """
    Coordinates WebDiscoveryAgent -> ExtractionAgent -> Pydantic ValidationAgent
    for both live listings (if a public feed/page is accessible) and promo banners.
    """

    def __init__(self) -> None:
        self.web_agent = WebDiscoveryAgent()

    def sync_price_feed_if_configured(self) -> dict:
        """
        If PRICE_FEED_URL is set, fetch structured/unstructured listing updates,
        extract via AI, and validate via Pydantic.
        """
        feed_url = os.environ.get("PRICE_FEED_URL", "").strip()
        if not feed_url:
            return {"configured": False, "updated": 0, "staged": 0}

        updated = 0
        staged = 0
        try:
            resp = requests.get(feed_url, timeout=10)
            resp.raise_for_status()
            items = resp.json()
            if not isinstance(items, list):
                return {"configured": True, "updated": 0, "staged": 0}

            dishes_by_name = {d.name.lower(): d for d in Dish.objects.all()}
            for entry in items:
                dish_name = str(entry.get("dish_name", "")).strip().lower()
                app_name = str(entry.get("app_name", "")).strip().upper()
                raw_text = str(entry.get("raw_text", "")).strip()
                dish = dishes_by_name.get(dish_name)
                if not dish or not app_name or not raw_text:
                    continue
                res = ai_extract_and_upsert_listing(
                    dish=dish, app_name=app_name, raw_text=raw_text
                )
                if res.get("routed_to") == "LIVE":
                    updated += 1
                else:
                    staged += 1
        except Exception:
            pass

        return {"configured": True, "updated": updated, "staged": staged}

    def probe_sample_listings(self, limit: int = 4) -> dict:
        """
        Attempt polite public fetches on a sample of listings.
        Respects site blocks (403/WAF/CAPTCHA) without bypassing them.
        """
        results = {"ok": 0, "blocked": 0, "unreachable": 0}
        listings = AppListing.objects.select_related("dish").all()[:limit]
        for listing in listings:
            fetched = self.web_agent.fetch_public_page(listing.deep_link)
            st = fetched.get("status")
            if st == "OK" and fetched.get("text"):
                # Only update if AI extracts a high-confidence positive price
                try:
                    res = ai_extract_and_upsert_listing(
                        dish=listing.dish,
                        app_name=listing.app_name,
                        raw_text=fetched["text"],
                    )
                    if res.get("routed_to") == "LIVE":
                        results["ok"] += 1
                except Exception:
                    pass
            elif st == "BLOCKED_BY_SITE":
                results["blocked"] += 1
            elif st == "UNREACHABLE":
                results["unreachable"] += 1
        return results
