from __future__ import annotations

import json
import os
import re
from decimal import Decimal
from typing import Optional

import requests

from comparator.models import Dish
from comparator.services.ingestion import ingest_promo_text, upsert_listing_from_ai
from comparator.services.schemas import DetectedCoupon, ExtractedListing

GEMINI_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "gemini-2.5-flash:generateContent"
)


def _extract_json_object(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def _gemini_extract_listing(
    app_name: str,
    dish_name: str,
    raw_text: str = "",
    image_base64: str = "",
    image_mime: str = "image/png",
) -> Optional[dict]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    prompt = (
        "You are a structured food-delivery price extraction agent. "
        f"Extract the checkout pricing for '{dish_name}' on '{app_name}'. "
        "Return ONLY valid JSON matching this exact schema:\n"
        "{\n"
        f'  "app_name": "{app_name}",\n'
        '  "item_base_price": <number >= 0>,\n'
        '  "packaging_charge": <number >= 0>,\n'
        '  "delivery_fee": <number >= 0>,\n'
        '  "platform_fee": <number >= 0>,\n'
        '  "in_stock": <boolean>,\n'
        '  "is_estimated": <boolean>,\n'
        '  "confidence": <float between 0.0 and 1.0>\n'
        "}\n"
        "Do not compute GST or final totals. Set confidence < 0.75 if any core price is ambiguous.\n"
    )
    if raw_text:
        prompt += f"\nInput text:\n{raw_text}\n"

    parts: list[dict] = [{"text": prompt}]
    if image_base64:
        b64 = image_base64.split(",", 1)[-1].strip()
        parts.append({"inline_data": {"mime_type": image_mime, "data": b64}})

    resp = requests.post(
        f"{GEMINI_API_URL}?key={api_key}",
        json={
            "contents": [{"parts": parts}],
            "generationConfig": {"temperature": 0.1},
        },
        timeout=20,
    )
    resp.raise_for_status()
    data = resp.json()
    text_out = data["candidates"][0]["content"]["parts"][0]["text"]
    return _extract_json_object(text_out)


def _regex_extract_listing(app_name: str, raw_text: str) -> dict:
    """Deterministic fallback parser when GEMINI_API_KEY is not configured."""
    text = raw_text.strip()
    confidence = 0.50

    def _find_amount(patterns: list[str]) -> Optional[Decimal]:
        for pat in patterns:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                return Decimal(m.group(1))
        return None

    base = _find_amount(
        [
            r"(?:item(?:\s*(?:total|price|base))?|price|burger|pizza|sub|coffee|meal)\s*[:\-]?\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)",
            r"(?:₹|rs\.?|inr)\s*(\d+(?:\.\d{1,2})?)",
        ]
    )
    if base is not None:
        confidence += 0.25
    else:
        base = Decimal("0.00")

    pkg = _find_amount(
        [r"(?:packaging|pkg|packing|restaurant\s*charges?)\s*[:\-]?\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)"]
    )
    if pkg is not None:
        confidence += 0.08

    deliv = _find_amount(
        [r"(?:delivery(?:\s*fee)?)\s*[:\-]?\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)"]
    )
    if deliv is not None:
        confidence += 0.08

    plat = _find_amount(
        [r"(?:platform(?:\s*fee)?)\s*[:\-]?\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)"]
    )
    if plat is not None:
        confidence += 0.05

    if re.search(r"free\s*delivery", text, re.IGNORECASE):
        deliv = Decimal("0.00")

    in_stock = not bool(re.search(r"out\s*of\s*stock|unavailable|sold\s*out", text, re.IGNORECASE))

    return {
        "app_name": app_name,
        "item_base_price": base,
        "packaging_charge": pkg if pkg is not None else Decimal("0.00"),
        "delivery_fee": deliv if deliv is not None else Decimal("0.00"),
        "platform_fee": plat if plat is not None else Decimal("0.00"),
        "in_stock": in_stock,
        "is_estimated": False,
        "confidence": min(round(confidence, 2), 0.95),
    }


def ai_extract_and_upsert_listing(
    dish: Dish,
    app_name: str,
    raw_text: str = "",
    image_base64: str = "",
    image_mime: str = "image/png",
) -> dict:
    """
    Use Gemini (if GEMINI_API_KEY is set) or deterministic fallback parser to extract
    a listing, validate via Pydantic ExtractedListing, and route >= 0.75 to live DB
    or < 0.75 to StagingIngestion.
    """
    app_upper = app_name.strip().upper()
    used_llm = False
    payload: Optional[dict] = None

    if os.environ.get("GEMINI_API_KEY", "").strip():
        try:
            payload = _gemini_extract_listing(
                app_name=app_upper,
                dish_name=dish.name,
                raw_text=raw_text,
                image_base64=image_base64,
                image_mime=image_mime,
            )
            if payload is not None:
                used_llm = True
        except Exception:
            payload = None

    if payload is None:
        if not raw_text.strip():
            # Image-only without GEMINI_API_KEY -> low confidence staging
            payload = {
                "app_name": app_upper,
                "item_base_price": Decimal("0.00"),
                "packaging_charge": Decimal("0.00"),
                "delivery_fee": Decimal("0.00"),
                "platform_fee": Decimal("0.00"),
                "in_stock": True,
                "is_estimated": True,
                "confidence": 0.25,
            }
        else:
            payload = _regex_extract_listing(app_upper, raw_text)

    validated = ExtractedListing.model_validate(payload)
    route_result = upsert_listing_from_ai(dish=dish, payload=validated.model_dump())

    return {
        **route_result,
        "used_gemini": used_llm,
        "extracted": validated.model_dump(mode="json"),
    }


COUPON_FEW_SHOT_PROMPT = """You are Stage 1 of the NetBite 3-Stage Coupon AI Pipeline.
Extract messy Indian food-delivery promo copy or banner screenshots into strict JSON matching DetectedCoupon.
Never invent coupons not present in the input.

Examples (few-shot calibration):
1) Input (ZOMATO): "50% OFF up to ₹100 | Use TRYNEW above ₹159"
   Output: {"app_name":"ZOMATO","code":"TRYNEW","description":"50% OFF up to ₹100 above ₹159","scope":"PLATFORM","target_name":null,"excluded_categories":[],"discount_type":"PERCENT","discount_value":50,"max_discount_cap":100,"min_order_value":159,"requires_membership":false,"payment_tag":"","confidence":0.95}
2) Input (SWIGGY): "Flat ₹120 OFF on orders above ₹299 | Code SAVE120 | Not valid on beverages & desserts"
   Output: {"app_name":"SWIGGY","code":"SAVE120","description":"Flat ₹120 OFF above ₹299 excluding beverages & desserts","scope":"PLATFORM","target_name":null,"excluded_categories":["Cafe & Beverages","Desserts"],"discount_type":"FLAT","discount_value":120,"max_discount_cap":null,"min_order_value":299,"requires_membership":false,"payment_tag":"","confidence":0.92}
3) Input (ZOMATO): "Gold Exclusive: Valid only on Chicken Whopper | Flat ₹75 OFF above ₹199 | Use WHOPPER75 via UPI"
   Output: {"app_name":"ZOMATO","code":"WHOPPER75","description":"Gold Exclusive ₹75 OFF on Chicken Whopper via UPI","scope":"DISH","target_name":"Chicken Whopper","excluded_categories":[],"discount_type":"FLAT","discount_value":75,"max_discount_cap":null,"min_order_value":199,"requires_membership":true,"payment_tag":"UPI","confidence":0.93}
"""


def _gemini_extract_coupon(
    app_name: str,
    raw_text: str = "",
    image_base64: str = "",
    image_mime: str = "image/png",
) -> Optional[dict]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    prompt = (
        f"{COUPON_FEW_SHOT_PROMPT}\n"
        f"Now extract for app_name='{app_name}'. Return ONLY valid JSON (no markdown).\n"
    )
    if raw_text:
        prompt += f"Banner/Promo Text:\n{raw_text}\n"

    parts: list[dict] = [{"text": prompt}]
    if image_base64:
        b64 = image_base64.split(",", 1)[-1].strip()
        parts.append({"inline_data": {"mime_type": image_mime, "data": b64}})

    resp = requests.post(
        f"{GEMINI_API_URL}?key={api_key}",
        json={
            "contents": [{"parts": parts}],
            "generationConfig": {"temperature": 0.1},
        },
        timeout=20,
    )
    resp.raise_for_status()
    data = resp.json()
    text_out = data["candidates"][0]["content"]["parts"][0]["text"]
    return _extract_json_object(text_out)


def ai_extract_and_ingest_coupon(
    app_name: str,
    raw_text: str = "",
    image_base64: str = "",
    image_mime: str = "image/png",
    restaurant_id: Optional[int] = None,
    source_url: str = "",
) -> dict:
    """
    Stage 1 AI Coupon Extractor:
    - Uses Gemini few-shot/vision extraction when GEMINI_API_KEY is configured.
    - Falls back to deterministic rule/regex extractor when offline or unconfigured.
    - Validates via DetectedCoupon and routes >= 0.75 to Coupon, < 0.75 to StagingIngestion.
    """
    app_upper = app_name.strip().upper()
    used_llm = False

    def _llm_hook(text_in: str, app_in: str) -> dict:
        nonlocal used_llm
        extracted = _gemini_extract_coupon(
            app_name=app_in,
            raw_text=text_in,
            image_base64=image_base64,
            image_mime=image_mime,
        )
        if extracted is None:
            raise RuntimeError("Gemini not configured")
        used_llm = True
        return extracted

    hook = _llm_hook if os.environ.get("GEMINI_API_KEY", "").strip() else None
    try:
        res = ingest_promo_text(
            raw_text=raw_text or "Banner image upload",
            app_name=app_upper,
            llm_hook=hook,
            restaurant_id=restaurant_id,
            source_url=source_url,
        )
    except Exception:
        # Fallback to deterministic rule parser if LLM call fails
        res = ingest_promo_text(
            raw_text=raw_text or "Banner image upload",
            app_name=app_upper,
            llm_hook=None,
            restaurant_id=restaurant_id,
            source_url=source_url,
        )
        used_llm = False

    return {
        **res,
        "used_gemini": used_llm,
    }
