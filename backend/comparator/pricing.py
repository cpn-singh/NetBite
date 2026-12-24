from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable, Optional, Sequence

TWO_PLACES = Decimal("0.01")
ZERO = Decimal("0.00")
FIVE_PERCENT = Decimal("0.05")
EIGHTEEN_PERCENT = Decimal("0.18")
MEMBERSHIP_FREE_DELIVERY_THRESHOLD = Decimal("199.00")


def _q(val: Decimal) -> Decimal:
    return val.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def _to_decimal(val: Decimal | int | float | str | None) -> Decimal:
    if val is None:
        return ZERO
    if isinstance(val, Decimal):
        return val
    return Decimal(str(val))


def _fmt_rupees(val: Decimal) -> str:
    q = _q(val)
    if q == q.to_integral_value():
        return str(int(q))
    return f"{q:.2f}"


@dataclass(frozen=True)
class CustomCouponInput:
    """Lightweight coupon representation for user-supplied one-time codes."""
    code: str
    discount_type: str = "FLAT"
    discount_value: Decimal = ZERO
    max_discount_cap: Optional[Decimal] = None
    min_order_value: Decimal = ZERO
    scope: str = "PLATFORM"
    target_name: Optional[str] = None
    restaurant_id: Optional[int] = None
    requires_membership: bool = False
    payment_tag: str = ""
    expires_at: Optional[datetime] = None
    is_active: bool = True
    description: str = "Custom user coupon"


def filter_eligible_coupons(
    coupons: Iterable,
    dish_name: str | Sequence[str],
    category: str | Sequence[str],
    has_membership: bool,
    payment_tag: str = "",
    now: Optional[datetime] = None,
    restaurant_id: Optional[int] = None,
) -> list:
    """
    Filter coupons by active status, expiry, membership, payment method, and scope.
    Does NOT filter out coupons based on min_order_value so callers can compute
    both currently applicable coupons and next-best-coupon upsell nudges.
    """
    if now is None:
        from django.utils import timezone
        now = timezone.now()

    dish_names = (
        [dish_name.lower()]
        if isinstance(dish_name, str)
        else [d.lower() for d in dish_name if d]
    )
    categories = (
        [category.lower()]
        if isinstance(category, str)
        else [c.lower() for c in category if c]
    )
    normalized_payment = (payment_tag or "").strip().upper()

    eligible = []
    for c in coupons:
        if not getattr(c, "is_active", True):
            continue

        expires_at = getattr(c, "expires_at", None)
        if expires_at is not None and expires_at <= now:
            continue

        if getattr(c, "requires_membership", False) and not has_membership:
            continue

        c_payment = (getattr(c, "payment_tag", "") or "").strip().upper()
        if c_payment and c_payment != normalized_payment:
            continue

        excluded = [
            str(ec).strip().lower()
            for ec in (getattr(c, "excluded_categories", None) or [])
            if str(ec).strip()
        ]
        if excluded and categories:
            # Eligible only if at least one item category is NOT excluded
            non_excluded = [
                cat for cat in categories if not any(ex in cat or cat in ex for ex in excluded)
            ]
            if not non_excluded:
                continue

        scope = getattr(c, "scope", "PLATFORM")
        target = (getattr(c, "target_name", None) or "").strip().lower()
        c_rest_id = getattr(c, "restaurant_id", None)

        if scope == "RESTAURANT":
            if c_rest_id is not None and restaurant_id is not None and c_rest_id != restaurant_id:
                continue
        elif scope == "CATEGORY":
            if target and not any(target == cat or target in cat for cat in categories):
                continue
        elif scope == "DISH":
            if target and not any(target in dn for dn in dish_names):
                continue

        eligible.append(c)

    return eligible


def calculate_coupon_discount(
    coupon,
    item_total: Decimal | int | float,
    delivery_fee: Decimal | int | float,
) -> Decimal:
    """
    Deterministically compute discount in INR (Decimal, ROUND_HALF_UP) for a single coupon.
    """
    item_total_d = max(ZERO, _to_decimal(item_total))
    delivery_d = max(ZERO, _to_decimal(delivery_fee))
    dtype = getattr(coupon, "discount_type", "FLAT")
    dval = max(ZERO, _to_decimal(getattr(coupon, "discount_value", ZERO)))
    cap = getattr(coupon, "max_discount_cap", None)
    cap_d = _to_decimal(cap) if cap is not None else None

    if dtype == "FLAT":
        discount = min(dval, item_total_d)
        if cap_d is not None and cap_d > ZERO:
            discount = min(discount, cap_d)
        return _q(discount)

    if dtype == "PERCENT":
        raw_discount = _q((item_total_d * dval) / Decimal("100"))
        if cap_d is not None and cap_d > ZERO:
            raw_discount = min(raw_discount, cap_d)
        return _q(min(raw_discount, item_total_d))

    if dtype == "FREE_DELIVERY":
        if dval > ZERO:
            return _q(min(delivery_d, dval))
        return _q(delivery_d)

    return ZERO


def evaluate_best_checkout(
    item_total: Decimal | int | float,
    packaging: Decimal | int | float,
    delivery_fee: Decimal | int | float,
    platform_fee: Decimal | int | float,
    coupons: Iterable,
    has_membership: bool = False,
    payment_tag: str = "",
    dish_name: str | Sequence[str] = "",
    category: str | Sequence[str] = "",
    restaurant_id: Optional[int] = None,
    now: Optional[datetime] = None,
) -> dict:
    """
    Compute the exact final checkout bill across:
    - Membership free-delivery waiver (when has_membership=True and item_total >= ₹199)
    - Best eligible coupon auto-selection
    - Next-best-coupon upsell nudge
    - GST: 5% on max(0, item_total + packaging - food_discount) + 18% on (effective_delivery + platform_fee)
    """
    item_total_d = _q(max(ZERO, _to_decimal(item_total)))
    packaging_d = _q(max(ZERO, _to_decimal(packaging)))
    delivery_d = _q(max(ZERO, _to_decimal(delivery_fee)))
    platform_d = _q(max(ZERO, _to_decimal(platform_fee)))

    # Membership free-delivery waiver
    membership_waiver_applied = bool(
        has_membership and item_total_d >= MEMBERSHIP_FREE_DELIVERY_THRESHOLD and delivery_d > ZERO
    )
    effective_delivery = ZERO if (has_membership and item_total_d >= MEMBERSHIP_FREE_DELIVERY_THRESHOLD) else delivery_d
    membership_delivery_saved = _q(delivery_d - effective_delivery)

    eligible = filter_eligible_coupons(
        coupons=coupons,
        dish_name=dish_name,
        category=category,
        has_membership=has_membership,
        payment_tag=payment_tag,
        now=now,
        restaurant_id=restaurant_id,
    )

    best_coupon = None
    best_discount = ZERO
    best_is_delivery_coupon = False

    locked_candidates = []

    for c in eligible:
        min_order = _q(max(ZERO, _to_decimal(getattr(c, "min_order_value", ZERO))))
        if item_total_d >= min_order:
            disc = calculate_coupon_discount(c, item_total_d, effective_delivery)
            if disc > best_discount:
                best_discount = disc
                best_coupon = c
                best_is_delivery_coupon = getattr(c, "discount_type", "") == "FREE_DELIVERY"
        else:
            amount_needed = _q(min_order - item_total_d)
            potential_disc = calculate_coupon_discount(c, min_order, effective_delivery)
            locked_candidates.append((c, amount_needed, potential_disc))

    if best_is_delivery_coupon:
        delivery_discount = min(effective_delivery, best_discount)
        food_discount = ZERO
        effective_delivery_after_coupon = _q(effective_delivery - delivery_discount)
    else:
        delivery_discount = ZERO
        food_discount = best_discount
        effective_delivery_after_coupon = effective_delivery

    # GST calculation
    food_taxable = max(ZERO, _q(item_total_d + packaging_d - food_discount))
    food_gst = _q(food_taxable * FIVE_PERCENT)

    service_taxable = max(ZERO, _q(effective_delivery_after_coupon + platform_d))
    service_gst = _q(service_taxable * EIGHTEEN_PERCENT)

    gst_total = _q(food_gst + service_gst)
    final_price = _q(food_taxable + service_taxable + gst_total)

    # Next best coupon nudge
    next_best_coupon = None
    better_locked = [
        (c, needed, pot)
        for (c, needed, pot) in locked_candidates
        if pot > best_discount
    ]
    if better_locked:
        # Prefer highest potential discount, then smallest amount needed
        better_locked.sort(key=lambda x: (-x[2], x[1]))
        nc, needed, pot = better_locked[0]
        next_best_coupon = {
            "code": nc.code,
            "description": getattr(nc, "description", ""),
            "amount_needed": float(needed),
            "potential_discount": float(pot),
            "message": f"Add ₹{_fmt_rupees(needed)} more to unlock ₹{_fmt_rupees(pot)} off with {nc.code}",
        }

    applied_coupon = None
    if best_coupon is not None and best_discount > ZERO:
        applied_coupon = {
            "code": best_coupon.code,
            "description": getattr(best_coupon, "description", ""),
            "discount_type": getattr(best_coupon, "discount_type", "FLAT"),
            "discount_amount": float(best_discount),
            "confidence_score": float(getattr(best_coupon, "confidence_score", 1.0)),
            "is_estimated": bool(getattr(best_coupon, "is_estimated", False)),
        }

    return {
        "item_base_price": float(item_total_d),
        "packaging_charge": float(packaging_d),
        "original_delivery_fee": float(delivery_d),
        "effective_delivery_fee": float(effective_delivery_after_coupon),
        "membership_waiver_applied": membership_waiver_applied,
        "membership_delivery_saved": float(membership_delivery_saved),
        "platform_fee": float(platform_d),
        "coupon_discount": float(best_discount),
        "food_gst": float(food_gst),
        "service_gst": float(service_gst),
        "gst_total": float(gst_total),
        "final_price": float(final_price),
        "applied_coupon": applied_coupon,
        "next_best_coupon": next_best_coupon,
    }
