from __future__ import annotations

import asyncio
import json
import os
import re
import threading
import uuid
from decimal import Decimal
from typing import Optional

from django.db import close_old_connections, transaction
from django.utils import timezone
from pydantic import ValidationError

from comparator.models import (
    AppListing,
    AppName,
    Dish,
    LocationZone,
    StagingIngestion,
    StagingStatus,
)
from comparator.services.ai_agent import ai_extract_and_ingest_coupon
from comparator.services.link_resolver import validate_zomato_outlet_url
from comparator.services.schemas import BrowserAgentExtraction

CONFIDENCE_THRESHOLD = 0.75

_JOBS_LOCK = threading.Lock()
_JOB_STORE: dict[str, dict] = {}


def _is_verified_platform_url(app_name: str, url: str) -> bool:
    clean = (url or "").strip()
    if app_name == AppName.ZOMATO:
        return validate_zomato_outlet_url(clean)
    if app_name == AppName.SWIGGY:
        return clean.startswith("https://www.swiggy.com/restaurants/")
    return False


def validate_and_persist_browser_result(
    dish: Dish,
    zone: Optional[LocationZone],
    app_name: str,
    raw_result: dict,
) -> dict:
    """
    Validate browser-use extraction via Pydantic BrowserAgentExtraction.
    - confidence < 0.75 or invalid/missing/non-positive price -> StagingIngestion (PENDING).
    - confidence >= 0.75 -> atomic AppListing upsert + optional Coupon ingestion.
    - Only sets is_url_verified=True if landed_url passes strict URL validation.
    """
    app_upper = app_name.strip().upper()
    try:
        validated = BrowserAgentExtraction.model_validate(
            {**raw_result, "app_name": app_upper}
        )
    except ValidationError as exc:
        staging = StagingIngestion.objects.create(
            source_type="BROWSER_LISTING",
            app_name=app_upper,
            raw_text=json.dumps(raw_result, default=str),
            raw_payload={
                "errors": json.loads(exc.json()),
                "raw": json.loads(json.dumps(raw_result, default=str)),
            },
            confidence_score=float(raw_result.get("confidence", 0.0) or 0.0),
            status=StagingStatus.PENDING,
        )
        return {
            "routed_to": "STAGING",
            "reason": "ValidationError",
            "staging_id": staging.id,
        }

    if validated.confidence < CONFIDENCE_THRESHOLD:
        staging = StagingIngestion.objects.create(
            source_type="BROWSER_LISTING",
            app_name=app_upper,
            raw_text=validated.coupon_text,
            raw_payload=validated.model_dump(mode="json"),
            confidence_score=validated.confidence,
            status=StagingStatus.PENDING,
        )
        return {
            "routed_to": "STAGING",
            "reason": "LowConfidence",
            "staging_id": staging.id,
            "confidence": validated.confidence,
        }

    landed = validated.landed_url.strip()
    is_verified = _is_verified_platform_url(app_upper, landed)

    with transaction.atomic():
        existing = AppListing.objects.filter(
            dish=dish, app_name=app_upper, zone=zone
        ).first()
        now = timezone.now()

        if existing:
            existing.item_base_price = validated.item_base_price
            existing.packaging_charge = validated.packaging_charge
            existing.base_delivery_fee = validated.delivery_fee
            existing.delivery_fee = validated.delivery_fee
            existing.platform_fee = validated.platform_fee
            existing.confidence_score = validated.confidence
            existing.is_estimated = False
            existing.last_synced = now
            if is_verified:
                existing.outlet_order_url = landed
                existing.is_url_verified = True
                existing.deep_link = landed
            existing.save()
            listing = existing
            created = False
        else:
            listing = AppListing.objects.create(
                dish=dish,
                zone=zone,
                app_name=app_upper,
                deep_link=landed if is_verified else "",
                outlet_order_url=landed if is_verified else "",
                is_url_verified=is_verified,
                item_base_price=validated.item_base_price,
                packaging_charge=validated.packaging_charge,
                base_delivery_fee=validated.delivery_fee,
                delivery_fee=validated.delivery_fee,
                platform_fee=validated.platform_fee,
                confidence_score=validated.confidence,
                is_estimated=False,
                last_synced=now,
            )
            created = True

        coupon_result = None
        if validated.coupon_text.strip():
            coupon_result = ai_extract_and_ingest_coupon(
                app_name=app_upper,
                raw_text=validated.coupon_text.strip(),
                restaurant_id=dish.restaurant_id,
                source_url=landed if is_verified else "",
            )

    return {
        "routed_to": "LIVE",
        "created": created,
        "listing_id": listing.id,
        "is_url_verified": is_verified,
        "confidence": validated.confidence,
        "coupon_result": coupon_result,
    }


def _extract_json_from_text(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


async def run_browser_lookup_async(
    dish: Dish,
    zone: LocationZone,
    app_name: str,
) -> dict:
    """
    Launch headless Chromium via browser-use + Playwright + Gemini to look up
    live item price, visible coupon banner, and verified outlet URL.
    Never bypasses CAPTCHAs or anti-bot gates.
    """
    api_key = (
        os.environ.get("GEMINI_API_KEY", "").strip()
        or os.environ.get("GOOGLE_API_KEY", "").strip()
    )
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY (or GOOGLE_API_KEY) is required for browser-use agent."
        )

    from browser_use import Agent, Browser
    from langchain_google_genai import ChatGoogleGenerativeAI

    app_upper = app_name.strip().upper()
    start_url = (
        f"https://www.zomato.com/{zone.zomato_city_slug}/order-food-online"
        if app_upper == AppName.ZOMATO
        else "https://www.swiggy.com/"
    )

    task = (
        f"1. Open {start_url}.\n"
        f"2. If a CAPTCHA, Cloudflare verification, or mandatory login gate blocks access, "
        f'STOP immediately and return JSON: {{"item_base_price": 0, "confidence": 0.0, "coupon_text": "BLOCKED_BY_SITE", "landed_url": ""}}.\n'
        f"3. Set delivery location to '{zone.name}, {zone.city} ({zone.pincode})'.\n"
        f"4. Search for '{dish.restaurant.name} {dish.name}' and open the matching outlet menu.\n"
        f"5. Read the exact item base price in INR, any visible coupon banner text, and the current page URL.\n"
        f"6. Return ONLY valid JSON:\n"
        f'{{"item_base_price": <number>, "packaging_charge": <number>, "delivery_fee": <number>, '
        f'"platform_fee": <number>, "coupon_text": "<string>", "landed_url": "<current url>", "confidence": <0.0-1.0>}}'
    )

    llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", google_api_key=api_key)
    browser = Browser(headless=True)

    try:
        agent = Agent(task=task, llm=llm, browser=browser, max_actions_per_step=4)
        history = await agent.run(max_steps=15)
        final_text = ""
        if hasattr(history, "final_result") and callable(history.final_result):
            final_text = str(history.final_result() or "")
        else:
            final_text = str(history)
        raw_result = _extract_json_from_text(final_text)
    except Exception as exc:
        raw_result = {
            "item_base_price": 0,
            "confidence": 0.0,
            "coupon_text": f"Agent error: {exc}",
            "landed_url": "",
        }
    finally:
        if hasattr(browser, "close"):
            try:
                await browser.close()
            except Exception:
                pass

    return validate_and_persist_browser_result(
        dish=dish, zone=zone, app_name=app_upper, raw_result=raw_result
    )


def _background_runner(job_id: str, dish_id: int, zone_slug: str, app_name: str) -> None:
    close_old_connections()
    with _JOBS_LOCK:
        _JOB_STORE[job_id]["status"] = "RUNNING"
        _JOB_STORE[job_id]["started_at"] = timezone.now().isoformat()

    try:
        dish = Dish.objects.select_related("restaurant").get(id=dish_id)
        zone = LocationZone.objects.get(slug=zone_slug)
        result = asyncio.run(run_browser_lookup_async(dish, zone, app_name))
        with _JOBS_LOCK:
            _JOB_STORE[job_id]["status"] = "COMPLETED"
            _JOB_STORE[job_id]["result"] = result
            _JOB_STORE[job_id]["finished_at"] = timezone.now().isoformat()
    except Exception as exc:
        with _JOBS_LOCK:
            _JOB_STORE[job_id]["status"] = "FAILED"
            _JOB_STORE[job_id]["error"] = str(exc)
            _JOB_STORE[job_id]["finished_at"] = timezone.now().isoformat()
    finally:
        close_old_connections()


def enqueue_browser_lookup(dish_id: int, zone_slug: str, app_name: str) -> str:
    """Enqueue async browser lookup in a daemon thread; returns job_id immediately."""
    job_id = str(uuid.uuid4())
    with _JOBS_LOCK:
        _JOB_STORE[job_id] = {
            "job_id": job_id,
            "dish_id": dish_id,
            "zone_slug": zone_slug,
            "app_name": app_name.upper(),
            "status": "PENDING",
            "created_at": timezone.now().isoformat(),
        }

    thread = threading.Thread(
        target=_background_runner,
        args=(job_id, dish_id, zone_slug, app_name),
        daemon=True,
    )
    thread.start()
    return job_id


def get_browser_job(job_id: str) -> Optional[dict]:
    with _JOBS_LOCK:
        job = _JOB_STORE.get(job_id)
        return dict(job) if job else None
