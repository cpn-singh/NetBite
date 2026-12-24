from __future__ import annotations

import re
from decimal import Decimal
from typing import Callable, Optional

from django.utils import timezone

from comparator.models import AppListing, Coupon, Dish, StagingIngestion, StagingStatus
from comparator.services.schemas import DetectedCoupon, ExtractedListing

CONFIDENCE_THRESHOLD = 0.75


def upsert_listing_from_ai(dish: Dish, payload: dict) -> dict:
    """
    Validate AI-extracted listing via Pydantic.
    Auto-apply to AppListing if confidence >= 0.75; otherwise route to StagingIngestion.
    """
    validated = ExtractedListing.model_validate(payload)

    if validated.confidence < CONFIDENCE_THRESHOLD:
        staging = StagingIngestion.objects.create(
            source_type="LISTING",
            app_name=validated.app_name,
            raw_payload=validated.model_dump(mode="json"),
            confidence_score=validated.confidence,
            status=StagingStatus.PENDING,
        )
        return {
            "routed_to": "STAGING",
            "staging_id": staging.id,
            "confidence": validated.confidence,
        }

    listing, created = AppListing.objects.update_or_create(
        dish=dish,
        app_name=validated.app_name,
        defaults={
            "deep_link": validated.deep_link,
            "item_base_price": validated.item_base_price,
            "packaging_charge": validated.packaging_charge,
            "delivery_fee": validated.delivery_fee,
            "platform_fee": validated.platform_fee,
            "in_stock": validated.in_stock,
            "is_estimated": validated.is_estimated,
            "confidence_score": validated.confidence,
            "last_synced": timezone.now(),
        },
    )
    return {
        "routed_to": "LIVE",
        "created": created,
        "listing_id": listing.id,
        "confidence": validated.confidence,
    }


def parse_promo_text_to_coupon(
    raw_text: str,
    app_name: str,
    llm_hook: Optional[Callable[[str, str], dict]] = None,
) -> DetectedCoupon:
    """
    Parse promo strings like '50% OFF up to ₹100 | Use TRYNEW above ₹159'
    into a validated DetectedCoupon using an optional LLM hook or deterministic regex fallback.
    """
    if llm_hook is not None:
        raw_dict = llm_hook(raw_text, app_name)
        return DetectedCoupon.model_validate(raw_dict)

    text = raw_text.strip()
    app_upper = app_name.strip().upper()
    confidence = 0.45

    # Extract coupon code
    code_match = re.search(
        r"(?:use(?:\s+code)?|code|apply)\s+([A-Z0-9]{3,20})", text, re.IGNORECASE
    )
    if code_match:
        code = code_match.group(1).upper()
        confidence += 0.20
    else:
        fallback_tokens = re.findall(r"\b[A-Z][A-Z0-9]{3,15}\b", text)
        code = fallback_tokens[0] if fallback_tokens else "PROMO"

    # Extract discount type & value
    pct_match = re.search(r"(\d{1,2})\s*%\s*off", text, re.IGNORECASE)
    flat_match = re.search(
        r"(?:flat|save|get)\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)\s*(?:off)?",
        text,
        re.IGNORECASE,
    )
    free_del_match = re.search(r"free\s*delivery", text, re.IGNORECASE)

    discount_type = "FLAT"
    discount_value = Decimal("0.00")
    max_cap: Optional[Decimal] = None

    if pct_match:
        discount_type = "PERCENT"
        discount_value = Decimal(pct_match.group(1))
        confidence += 0.15
    elif flat_match:
        discount_type = "FLAT"
        discount_value = Decimal(flat_match.group(1))
        confidence += 0.15
    elif free_del_match:
        discount_type = "FREE_DELIVERY"
        discount_value = Decimal("0.00")
        confidence += 0.15

    # Extract max cap ("up to ₹100")
    cap_match = re.search(
        r"(?:up\s*to|upto|max)\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)",
        text,
        re.IGNORECASE,
    )
    if cap_match:
        max_cap = Decimal(cap_match.group(1))
        confidence += 0.05

    # Extract min order ("above ₹159" / "min order ₹199" / "orders over ₹249")
    mov_match = re.search(
        r"(?:above|min(?:imum)?(?:\s*order)?|over|on\s*orders?\s*(?:of|above)?)\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)",
        text,
        re.IGNORECASE,
    )
    min_order_value = Decimal(mov_match.group(1)) if mov_match else Decimal("0.00")
    if mov_match:
        confidence += 0.10

    # Payment tag detection
    payment_tag = ""
    if re.search(r"\bUPI\b", text, re.IGNORECASE):
        payment_tag = "UPI"
    elif re.search(r"\bHDFC\b", text, re.IGNORECASE):
        payment_tag = "HDFC"

    requires_membership = bool(
        re.search(r"\b(gold|swiggy\s*one|one\s*member|membership)\b", text, re.IGNORECASE)
    )

    # Scope & target_name detection
    scope = "PLATFORM"
    target_name: Optional[str] = None

    cat_map = {
        "pizza": "Pizza",
        "pizzas": "Pizza",
        "burger": "Burgers",
        "burgers": "Burgers",
        "biryani": "Biryani",
        "beverages": "Cafe & Beverages",
        "coffee": "Cafe & Beverages",
        "dessert": "Desserts",
        "desserts": "Desserts",
        "sub": "Sandwiches & Wraps",
        "subs": "Sandwiches & Wraps",
        "wraps": "Sandwiches & Wraps",
    }
    text_for_scope = re.sub(
        r"(?:excluding|except|not\s+valid\s+on)\s+[A-Za-z0-9\s,&]+",
        "",
        text,
        flags=re.IGNORECASE,
    )
    dish_match = re.search(
        r"(?:valid\s+only\s+on|only\s+on|valid\s+on)\s+([A-Za-z0-9\s&\-\(\)]{3,40}?)(?:\s+(?:above|orders|with|use|$)|[|\.,]|$)",
        text_for_scope,
        re.IGNORECASE,
    )
    if dish_match:
        candidate = dish_match.group(1).strip()
        cand_lower = candidate.lower()
        if cand_lower in cat_map:
            scope = "CATEGORY"
            target_name = cat_map[cand_lower]
        else:
            scope = "DISH"
            target_name = candidate
        confidence += 0.05
    else:
        for kw, cat_val in cat_map.items():
            if re.search(rf"\b(?:on|for)\s+{kw}\b", text_for_scope, re.IGNORECASE):
                scope = "CATEGORY"
                target_name = cat_val
                break

    # Excluded categories detection ("excluding beverages & desserts", "not valid on beverages")
    excluded_categories: list[str] = []
    excl_match = re.search(
        r"(?:excluding|except|not\s+valid\s+on)\s+([A-Za-z0-9\s,&]+?)(?:[|\.]|$)",
        text,
        re.IGNORECASE,
    )
    if excl_match:
        excl_raw = excl_match.group(1).lower()
        for kw, cat_val in cat_map.items():
            if re.search(rf"\b{kw}\b", excl_raw) and cat_val not in excluded_categories:
                excluded_categories.append(cat_val)

    confidence = min(round(confidence, 2), 0.95)

    return DetectedCoupon(
        app_name=app_upper,  # type: ignore[arg-type]
        code=code,
        description=text[:300],
        scope=scope,  # type: ignore[arg-type]
        target_name=target_name,
        excluded_categories=excluded_categories,
        discount_type=discount_type,  # type: ignore[arg-type]
        discount_value=discount_value,
        max_discount_cap=max_cap,
        min_order_value=min_order_value,
        requires_membership=requires_membership,
        payment_tag=payment_tag,
        captured_at=timezone.now(),
        confidence=confidence,
    )


def ingest_promo_text(
    raw_text: str,
    app_name: str,
    llm_hook: Optional[Callable[[str, str], dict]] = None,
    restaurant_id: Optional[int] = None,
    source_url: str = "",
) -> dict:
    """Parse raw promo text and save to Coupon if confidence >= 0.75, else StagingIngestion."""
    detected = parse_promo_text_to_coupon(raw_text, app_name, llm_hook=llm_hook)
    if restaurant_id is not None and detected.scope == "PLATFORM":
        detected.scope = "RESTAURANT"
    if source_url:
        detected.source_url = source_url

    if detected.confidence < CONFIDENCE_THRESHOLD:
        staging = StagingIngestion.objects.create(
            source_type="COUPON",
            app_name=detected.app_name,
            raw_text=raw_text,
            raw_payload=detected.model_dump(mode="json"),
            confidence_score=detected.confidence,
            status=StagingStatus.PENDING,
        )
        return {
            "routed_to": "STAGING",
            "staging_id": staging.id,
            "detected": detected.model_dump(mode="json"),
        }

    coupon, created = Coupon.objects.update_or_create(
        app_name=detected.app_name,
        code=detected.code,
        defaults={
            "restaurant_id": restaurant_id,
            "description": detected.description,
            "scope": detected.scope,
            "target_name": detected.target_name,
            "excluded_categories": detected.excluded_categories,
            "discount_type": detected.discount_type,
            "discount_value": detected.discount_value,
            "max_discount_cap": detected.max_discount_cap,
            "min_order_value": detected.min_order_value,
            "requires_membership": detected.requires_membership,
            "payment_tag": detected.payment_tag,
            "source_url": detected.source_url,
            "captured_at": detected.captured_at or timezone.now(),
            "confidence_score": detected.confidence,
            "is_estimated": detected.confidence < 0.85,
            "expires_at": detected.expires_at,
            "is_active": True,
        },
    )
    return {
        "routed_to": "LIVE",
        "created": created,
        "coupon_id": coupon.id,
        "detected": detected.model_dump(mode="json"),
    }
