from __future__ import annotations

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
import math

from django.utils import timezone
from pydantic import ValidationError
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from comparator.models import AppName, Dish, LocationZone, Restaurant
from comparator.pricing import CustomCouponInput, evaluate_best_checkout
from comparator.services.ai_agent import (
    ai_extract_and_ingest_coupon,
    ai_extract_and_upsert_listing,
)
from comparator.services.auto_sync import run_auto_discovery_sync
from comparator.services.browser_worker import enqueue_browser_lookup, get_browser_job
from comparator.services.geo import find_nearest_zone_with_distance, haversine_km
from comparator.services.link_resolver import resolve_listing_url
from comparator.services.ingestion import ingest_promo_text
from comparator.services.sources import DatabasePriceSource

price_source = DatabasePriceSource()


def _parse_bool(val: str | bool | None) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return False
    return str(val).strip().lower() in {"1", "true", "yes", "on"}


def _membership_for_app(app_name: str, zomato_gold: bool, swiggy_one: bool) -> bool:
    if app_name == AppName.ZOMATO:
        return zomato_gold
    if app_name == AppName.SWIGGY:
        return swiggy_one
    return False


STANDARD_RADIUS_KM = 5.0
EXTRA_FEE_PER_KM = Decimal("10.00")
MAX_EXTRA_DELIVERY_FEE = Decimal("150.00")


def _compute_radius_surcharge(
    distance_km: float | None, zone_name: str = ""
) -> dict:
    """
    Deterministic 5 km standard delivery radius calculator.
    Beyond 5 km, adds ₹10/extra km (rounded up, capped at ₹150) plus 18% GST note.
    """
    if distance_km is None:
        return {
            "radius_km": STANDARD_RADIUS_KM,
            "distance_km": None,
            "within_radius": True,
            "extra_km": 0,
            "rate_per_km": float(EXTRA_FEE_PER_KM),
            "extra_delivery_fee": Decimal("0.00"),
            "extra_delivery_gst": Decimal("0.00"),
            "capped": False,
            "note": "",
        }

    zlabel = zone_name or "nearest zone"
    if distance_km <= STANDARD_RADIUS_KM:
        return {
            "radius_km": STANDARD_RADIUS_KM,
            "distance_km": round(distance_km, 2),
            "within_radius": True,
            "extra_km": 0,
            "rate_per_km": float(EXTRA_FEE_PER_KM),
            "extra_delivery_fee": Decimal("0.00"),
            "extra_delivery_gst": Decimal("0.00"),
            "capped": False,
            "note": (
                f"Detected location is {distance_km:.2f} km from {zlabel} "
                f"(within the 5 km standard delivery radius). No extra distance charge applies."
            ),
        }

    extra_km = math.ceil(distance_km - STANDARD_RADIUS_KM)
    raw_fee = Decimal(extra_km) * EXTRA_FEE_PER_KM
    capped = raw_fee > MAX_EXTRA_DELIVERY_FEE
    extra_fee = min(raw_fee, MAX_EXTRA_DELIVERY_FEE)
    extra_gst = (extra_fee * Decimal("0.18")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    cap_txt = " (capped at ₹150 max)" if capped else ""
    note = (
        f"Detected location is {distance_km:.2f} km from {zlabel} "
        f"({extra_km} km beyond the 5 km standard radius). "
        f"Extra delivery charge: {extra_km} km × ₹10/km = +₹{extra_fee:.0f}{cap_txt} "
        f"+ 18% GST (+₹{extra_gst:.2f}), already included in the final totals below."
    )
    return {
        "radius_km": STANDARD_RADIUS_KM,
        "distance_km": round(distance_km, 2),
        "within_radius": False,
        "extra_km": extra_km,
        "rate_per_km": float(EXTRA_FEE_PER_KM),
        "extra_delivery_fee": extra_fee,
        "extra_delivery_gst": extra_gst,
        "capped": capped,
        "note": note,
    }


def _serialize_zone(
    zone: LocationZone | None,
    oldest_sync=None,
    distance_km: float | None = None,
    detected_coords: dict | None = None,
    radius_info: dict | None = None,
) -> dict | None:
    if zone is None:
        return None
    payload = {
        "slug": zone.slug,
        "name": zone.name,
        "city": zone.city,
        "pincode": zone.pincode,
        "latitude": float(zone.latitude),
        "longitude": float(zone.longitude),
        "zomato_city_slug": zone.zomato_city_slug,
        "oldest_last_synced": oldest_sync.isoformat() if oldest_sync else None,
    }
    if distance_km is not None:
        payload["distance_km"] = distance_km
    if detected_coords is not None:
        payload["detected_coords"] = detected_coords
    if radius_info is not None:
        payload["delivery_radius_info"] = {
            **radius_info,
            "extra_delivery_fee": float(radius_info["extra_delivery_fee"]),
            "extra_delivery_gst": float(radius_info["extra_delivery_gst"]),
        }
    return payload


def _resolve_active_zone(
    zone_slug: str = "", lat_raw=None, lng_raw=None
) -> tuple[LocationZone | None, float | None, dict | None]:
    if lat_raw is not None and lng_raw is not None:
        try:
            lat_f = float(lat_raw)
            lng_f = float(lng_raw)
            zone, dist_km = find_nearest_zone_with_distance(lat_f, lng_f)
            return zone, dist_km, {"lat": lat_f, "lng": lng_f}
        except (TypeError, ValueError):
            pass
    if zone_slug and zone_slug.lower() != "all":
        return LocationZone.objects.filter(slug=zone_slug.strip()).first(), None, None
    if not zone_slug:
        return LocationZone.objects.first(), None, None
    return None, None, None


@api_view(["GET"])
def list_locations(request):
    price_source._ensure_db_ready()
    lat_raw = request.query_params.get("lat")
    lng_raw = request.query_params.get("lng") or request.query_params.get("lon")
    all_zones = list(LocationZone.objects.all())

    if lat_raw is not None and lng_raw is not None:
        try:
            lat_f, lng_f = float(lat_raw), float(lng_raw)
            with_dist = [
                (z, round(haversine_km(lat_f, lng_f, float(z.latitude), float(z.longitude)), 2))
                for z in all_zones
            ]
            with_dist.sort(key=lambda item: item[1])
            zones = [_serialize_zone(z, distance_km=d) for z, d in with_dist]
            return Response({"count": len(zones), "locations": zones})
        except (TypeError, ValueError):
            pass

    zones = [_serialize_zone(z) for z in all_zones]
    return Response({"count": len(zones), "locations": zones})


@api_view(["GET"])
def compare_dishes(request):
    try:
        return _compare_dishes_impl(request)
    except Exception as exc:
        return Response(
            {"error": f"{type(exc).__name__}: {exc}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


def _compare_dishes_impl(request):
    price_source._ensure_db_ready()
    query = request.query_params.get("q", "").strip()
    locality = request.query_params.get("locality", "").strip()
    zone_slug = request.query_params.get("zone", "").strip()
    lat_raw = request.query_params.get("lat")
    lng_raw = request.query_params.get("lng") or request.query_params.get("lon")
    zomato_gold = _parse_bool(request.query_params.get("zomato_gold"))
    swiggy_one = _parse_bool(request.query_params.get("swiggy_one"))
    payment_tag = request.query_params.get("payment", "").strip().upper()
    if payment_tag in {"ANY", "ALL", "NONE"}:
        payment_tag = ""

    active_zone, distance_km, detected_coords = _resolve_active_zone(
        zone_slug=zone_slug, lat_raw=lat_raw, lng_raw=lng_raw
    )
    radius_info = _compute_radius_surcharge(
        distance_km=distance_km,
        zone_name=active_zone.name if active_zone else "",
    )
    extra_delivery_fee = radius_info["extra_delivery_fee"]
    effective_zone_slug = active_zone.slug if active_zone else (zone_slug or "")

    dishes = price_source.search_dishes(
        query=query, locality=locality, zone_slug=effective_zone_slug
    )
    all_coupons = price_source.get_active_coupons(zone=active_zone)
    coupons_by_app = defaultdict(list)
    for c in all_coupons:
        coupons_by_app[c.app_name].append(c)

    now = timezone.now()
    oldest_sync = None
    results = []

    for dish in dishes:
        app_rows = []
        for listing in dish.listings.all():
            if not listing.in_stock:
                continue
            if oldest_sync is None or listing.last_synced < oldest_sync:
                oldest_sync = listing.last_synced
            has_mem = _membership_for_app(listing.app_name, zomato_gold, swiggy_one)
            bill = evaluate_best_checkout(
                item_total=listing.item_base_price,
                packaging=listing.packaging_charge,
                delivery_fee=listing.delivery_fee + extra_delivery_fee,
                platform_fee=listing.platform_fee,
                coupons=coupons_by_app.get(listing.app_name, []),
                has_membership=has_mem,
                payment_tag=payment_tag,
                dish_name=dish.name,
                category=dish.category,
                restaurant_id=dish.restaurant_id,
                now=now,
            )
            resolved_link = resolve_listing_url(
                listing, dish.restaurant, dish, zone=active_zone
            )
            app_rows.append(
                {
                    "app_name": listing.app_name,
                    "app_label": listing.get_app_name_display(),
                    "deep_link": listing.deep_link,
                    "action_url": resolved_link["url"],
                    "link_precision": resolved_link["link_precision"],
                    "copy_query": resolved_link["copy_query"],
                    "extra_delivery_fee": float(extra_delivery_fee),
                    "within_5km_radius": radius_info["within_radius"],
                    "is_estimated": listing.is_estimated,
                    "confidence_score": listing.confidence_score,
                    "last_synced": listing.last_synced.isoformat(),
                    **bill,
                }
            )

        if not app_rows:
            continue

        app_rows.sort(key=lambda x: x["final_price"])
        highest_price = max(r["final_price"] for r in app_rows)
        lowest_price = app_rows[0]["final_price"]

        for idx, row in enumerate(app_rows):
            row["is_best_deal"] = idx == 0
            row["savings_vs_highest"] = round(highest_price - row["final_price"], 2)

        results.append(
            {
                "dish_id": dish.id,
                "dish_name": dish.name,
                "category": dish.category,
                "is_veg": dish.is_veg,
                "image_url": dish.image_url,
                "restaurant": {
                    "id": dish.restaurant.id,
                    "name": dish.restaurant.name,
                    "locality": dish.restaurant.locality,
                    "city": dish.restaurant.city,
                },
                "best_app": app_rows[0]["app_name"],
                "best_final_price": lowest_price,
                "max_savings": round(highest_price - lowest_price, 2),
                "apps": app_rows,
            }
        )

    # Prioritize full multi-app comparisons (all 3: Zomato, Swiggy, Magicpin) first
    results.sort(
        key=lambda item: (
            -len(item["apps"]),
            -item["max_savings"],
            item["dish_name"].lower(),
        )
    )

    localities = list(
        Restaurant.objects.values_list("locality", flat=True)
        .distinct()
        .order_by("locality")
    )
    all_zones = list(LocationZone.objects.all())
    if detected_coords is not None:
        lat_f = detected_coords["lat"]
        lng_f = detected_coords["lng"]
        with_dist = [
            (z, round(haversine_km(lat_f, lng_f, float(z.latitude), float(z.longitude)), 2))
            for z in all_zones
        ]
        with_dist.sort(key=lambda item: item[1])
        zones = [_serialize_zone(z, distance_km=d) for z, d in with_dist]
    else:
        zones = [_serialize_zone(z) for z in all_zones]

    return Response(
        {
            "count": len(results),
            "localities": localities,
            "zones": zones,
            "active_zone": _serialize_zone(
                active_zone,
                oldest_sync=oldest_sync,
                distance_km=distance_km,
                detected_coords=detected_coords,
                radius_info=radius_info,
            ),
            "delivery_radius_info": {
                **radius_info,
                "extra_delivery_fee": float(radius_info["extra_delivery_fee"]),
                "extra_delivery_gst": float(radius_info["extra_delivery_gst"]),
            },
            "filters": {
                "q": query,
                "locality": locality or "All",
                "zone": effective_zone_slug or "all",
                "zomato_gold": zomato_gold,
                "swiggy_one": swiggy_one,
                "payment": payment_tag or "ANY",
            },
            "results": results,
        }
    )


@api_view(["POST"])
def compare_cart(request):
    data = request.data or {}
    items = data.get("items", [])
    if not isinstance(items, list) or not items:
        return Response(
            {"error": "Provide a non-empty 'items' list of {dish_id, quantity}."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    qty_by_dish: dict[int, int] = {}
    for entry in items:
        try:
            did = int(entry["dish_id"])
            qty = int(entry.get("quantity", 1))
        except (KeyError, TypeError, ValueError):
            return Response(
                {"error": "Each cart item must have integer dish_id and quantity."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if qty > 0:
            qty_by_dish[did] = qty_by_dish.get(did, 0) + qty

    if not qty_by_dish:
        return Response(
            {"error": "Cart must contain at least one item with quantity >= 1."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    zomato_gold = _parse_bool(data.get("zomato_gold"))
    swiggy_one = _parse_bool(data.get("swiggy_one"))
    payment_tag = str(data.get("payment", "")).strip().upper()
    if payment_tag in {"ANY", "ALL", "NONE"}:
        payment_tag = ""

    # Support either custom_coupon (single object) or custom_coupons (list)
    raw_custom = []
    if isinstance(data.get("custom_coupon"), dict):
        raw_custom.append(data["custom_coupon"])
    if isinstance(data.get("custom_coupons"), list):
        raw_custom.extend([c for c in data["custom_coupons"] if isinstance(c, dict)])

    custom_by_app: dict[str, list[CustomCouponInput]] = defaultdict(list)
    for cc in raw_custom:
        app_n = str(cc.get("app_name", "")).strip().upper()
        code = str(cc.get("code", "")).strip().upper()
        flat_disc = cc.get("flat_discount", 0)
        if app_n in AppName.values and code:
            try:
                disc_dec = Decimal(str(flat_disc))
            except Exception:
                continue
            if disc_dec > 0:
                custom_by_app[app_n].append(
                    CustomCouponInput(
                        code=code,
                        discount_type="FLAT",
                        discount_value=disc_dec,
                        description=f"Personal coupon {code}",
                    )
                )

    zone_slug = str(data.get("zone", "")).strip()
    lat_raw = data.get("lat")
    lng_raw = data.get("lng") if data.get("lng") is not None else data.get("lon")
    active_zone, distance_km, detected_coords = _resolve_active_zone(
        zone_slug=zone_slug, lat_raw=lat_raw, lng_raw=lng_raw
    )
    effective_zone_slug = active_zone.slug if active_zone else (zone_slug or "")

    dishes = price_source.get_dishes_by_ids(
        qty_by_dish.keys(), zone_slug=effective_zone_slug
    )
    dishes_map = {d.id: d for d in dishes}
    missing_ids = [did for did in qty_by_dish if did not in dishes_map]
    if missing_ids:
        return Response(
            {"error": f"Unknown dish_id(s): {missing_ids}"},
            status=status.HTTP_404_NOT_FOUND,
        )

    all_coupons = price_source.get_active_coupons(zone=active_zone)
    coupons_by_app = defaultdict(list)
    for c in all_coupons:
        coupons_by_app[c.app_name].append(c)

    now = timezone.now()
    dish_names = [d.name for d in dishes]
    categories = [d.category for d in dishes]
    restaurant_ids = {d.restaurant_id for d in dishes}
    single_rest_id = next(iter(restaurant_ids)) if len(restaurant_ids) == 1 else None

    available_apps = []
    unavailable_apps = []

    for app_choice in AppName.choices:
        app_code, app_label = app_choice
        item_total = Decimal("0.00")
        packaging_total = Decimal("0.00")
        delivery_fee = Decimal("0.00")
        platform_fee = Decimal("0.00")
        missing_dishes = []
        latest_sync = None
        any_estimated = False
        first_listing = None
        first_dish = None

        for did, qty in qty_by_dish.items():
            dish = dishes_map[did]
            listing = next(
                (l for l in dish.listings.all() if l.app_name == app_code and l.in_stock),
                None,
            )
            if listing is None:
                missing_dishes.append(dish.name)
                continue
            if first_listing is None:
                first_listing = listing
                first_dish = dish
            item_total += listing.item_base_price * qty
            packaging_total += listing.packaging_charge * qty
            delivery_fee = max(delivery_fee, listing.delivery_fee)
            platform_fee = max(platform_fee, listing.platform_fee)
            if listing.is_estimated:
                any_estimated = True
            if latest_sync is None or listing.last_synced > latest_sync:
                latest_sync = listing.last_synced

        if missing_dishes:
            unavailable_apps.append(
                {
                    "app_name": app_code,
                    "app_label": app_label,
                    "available": False,
                    "missing_dishes": missing_dishes,
                }
            )
            continue

        has_mem = _membership_for_app(app_code, zomato_gold, swiggy_one)
        app_coupons = list(coupons_by_app.get(app_code, [])) + custom_by_app.get(app_code, [])

        bill = evaluate_best_checkout(
            item_total=item_total,
            packaging=packaging_total,
            delivery_fee=delivery_fee,
            platform_fee=platform_fee,
            coupons=app_coupons,
            has_membership=has_mem,
            payment_tag=payment_tag,
            dish_name=dish_names,
            category=categories,
            restaurant_id=single_rest_id,
            now=now,
        )

        resolved_link = (
            resolve_listing_url(
                first_listing, first_dish.restaurant, first_dish, zone=active_zone
            )
            if first_listing and first_dish
            else {"url": "", "link_precision": "city_portal", "copy_query": ""}
        )

        available_apps.append(
            {
                "app_name": app_code,
                "app_label": app_label,
                "available": True,
                "action_url": resolved_link["url"],
                "link_precision": resolved_link["link_precision"],
                "copy_query": resolved_link["copy_query"],
                "is_estimated": any_estimated,
                "last_synced": latest_sync.isoformat() if latest_sync else None,
                **bill,
            }
        )

    available_apps.sort(key=lambda x: x["final_price"])
    if available_apps:
        highest_price = max(a["final_price"] for a in available_apps)
        for idx, row in enumerate(available_apps):
            row["is_best_deal"] = idx == 0
            row["savings_vs_highest"] = round(highest_price - row["final_price"], 2)

    return Response(
        {
            "active_zone": _serialize_zone(
                active_zone, distance_km=distance_km, detected_coords=detected_coords
            ),
            "item_count": sum(qty_by_dish.values()),
            "items": [
                {
                    "dish_id": did,
                    "dish_name": dishes_map[did].name,
                    "restaurant_name": dishes_map[did].restaurant.name,
                    "image_url": dishes_map[did].image_url,
                    "quantity": qty,
                }
                for did, qty in qty_by_dish.items()
            ],
            "apps": available_apps,
            "unavailable_apps": unavailable_apps,
        }
    )


@api_view(["POST"])
def ingest_promo(request):
    data = request.data or {}
    raw_text = str(data.get("raw_text", "")).strip()
    app_name = str(data.get("app_name", "")).strip().upper()
    image_base64 = str(data.get("image_base64", "")).strip()
    image_mime = str(data.get("image_mime", "image/png")).strip()
    source_url = str(data.get("source_url", "")).strip()
    restaurant_id = data.get("restaurant_id")

    if not app_name or (not raw_text and not image_base64):
        return Response(
            {"error": "'app_name' and either 'raw_text' or 'image_base64' are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        result = ai_extract_and_ingest_coupon(
            app_name=app_name,
            raw_text=raw_text,
            image_base64=image_base64,
            image_mime=image_mime,
            restaurant_id=int(restaurant_id) if restaurant_id else None,
            source_url=source_url,
        )
    except ValidationError as exc:
        return Response(
            {"error": "Validation failed", "details": exc.errors()},
            status=status.HTTP_400_BAD_REQUEST,
        )

    http_status = (
        status.HTTP_201_CREATED
        if result["routed_to"] == "LIVE"
        else status.HTTP_202_ACCEPTED
    )
    return Response(result, status=http_status)


@api_view(["POST"])
def ai_sync_price(request):
    data = request.data or {}
    dish_id = data.get("dish_id")
    app_name = str(data.get("app_name", "")).strip().upper()
    raw_text = str(data.get("raw_text", "")).strip()
    image_base64 = str(data.get("image_base64", "")).strip()
    image_mime = str(data.get("image_mime", "image/png")).strip()

    if not dish_id or not app_name or (not raw_text and not image_base64):
        return Response(
            {"error": "Provide 'dish_id', 'app_name', and either 'raw_text' or 'image_base64'."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        dish = Dish.objects.get(id=int(dish_id))
    except (Dish.DoesNotExist, TypeError, ValueError):
        return Response({"error": "Dish not found."}, status=status.HTTP_404_NOT_FOUND)

    try:
        result = ai_extract_and_upsert_listing(
            dish=dish,
            app_name=app_name,
            raw_text=raw_text,
            image_base64=image_base64,
            image_mime=image_mime,
        )
    except ValidationError as exc:
        return Response(
            {"error": "Validation failed", "details": exc.errors()},
            status=status.HTTP_400_BAD_REQUEST,
        )

    http_status = (
        status.HTTP_200_OK
        if result["routed_to"] == "LIVE"
        else status.HTTP_202_ACCEPTED
    )
    return Response(result, status=http_status)


@api_view(["GET", "POST"])
def cron_sync_offers(request):
    """Automated endpoint for Vercel Cron or background refresh."""
    summary = run_auto_discovery_sync(force=True)
    return Response(summary, status=status.HTTP_200_OK)


@api_view(["POST"])
def trigger_browser_lookup(request):
    """Non-blocking endpoint: enqueues async browser-use lookup and returns 202 immediately."""
    data = request.data or {}
    dish_id = data.get("dish_id")
    zone_slug = str(data.get("zone", "")).strip()
    app_name = str(data.get("app_name", AppName.ZOMATO)).strip().upper()

    if not dish_id or not zone_slug or app_name not in {AppName.ZOMATO, AppName.SWIGGY}:
        return Response(
            {"error": "Provide 'dish_id', 'zone', and 'app_name' (ZOMATO or SWIGGY)."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not Dish.objects.filter(id=int(dish_id)).exists():
        return Response({"error": "Dish not found."}, status=status.HTTP_404_NOT_FOUND)
    if not LocationZone.objects.filter(slug=zone_slug).exists():
        return Response({"error": "LocationZone not found."}, status=status.HTTP_404_NOT_FOUND)

    job_id = enqueue_browser_lookup(int(dish_id), zone_slug, app_name)
    return Response(
        {"job_id": job_id, "status": "PENDING"},
        status=status.HTTP_202_ACCEPTED,
    )


@api_view(["GET"])
def browser_lookup_status(request, job_id: str):
    job = get_browser_job(job_id)
    if job is None:
        return Response({"error": "Job not found."}, status=status.HTTP_404_NOT_FOUND)
    return Response(job, status=status.HTTP_200_OK)
