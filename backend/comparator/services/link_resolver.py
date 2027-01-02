from __future__ import annotations

from urllib.parse import quote, quote_plus, urlparse

from comparator.models import AppListing, AppName, Dish, Restaurant


def validate_zomato_outlet_url(url: str) -> bool:
    """
    Validate that a Zomato outlet URL is a genuine HTTPS zomato.com .../order link
    with a non-empty path segment (never an LLM-hallucinated slug).
    """
    if not url:
        return False
    clean = url.strip()
    if not clean.startswith("https://www.zomato.com/") or not clean.endswith("/order"):
        return False
    parsed = urlparse(clean)
    parts = [p for p in parsed.path.split("/") if p]
    # Expect at least [city, restaurant-slug, "order"]
    return len(parts) >= 3 and parts[-1] == "order" and " " not in clean


def resolve_listing_url(
    listing: AppListing,
    restaurant: Restaurant,
    dish: Dish,
    zone=None,
) -> dict:
    """
    3-tier URL resolver:
    1. dish_search (Swiggy direct query URL)
    2. outlet_direct (verified outlet_order_url with is_url_verified=True)
    3. city_portal (verified city/home portal fallback + copy_query)
    """
    copy_query = f"{restaurant.name} {dish.name}".strip()
    app_name = listing.app_name
    active_zone = zone or getattr(listing, "zone", None) or getattr(restaurant, "zone", None)
    loc_city = (
        f"{active_zone.name} {active_zone.city}"
        if active_zone
        else f"{restaurant.locality} {restaurant.city}"
    ).lower()
    is_noida = "noida" in loc_city
    zomato_slug = (
        active_zone.zomato_city_slug
        if active_zone and active_zone.zomato_city_slug
        else ("noida" if is_noida else "ncr")
    )

    if app_name == AppName.SWIGGY:
        url = f"https://www.swiggy.com/search?query={quote_plus(copy_query)}"
        return {
            "url": url,
            "link_precision": "dish_search",
            "copy_query": copy_query,
        }

    is_same_zone = (
        active_zone is None
        or getattr(listing, "zone_id", None) is None
        or listing.zone_id == active_zone.id
    )

    if app_name == AppName.ZOMATO:
        outlet_url = (listing.outlet_order_url or "").strip()
        if (
            is_same_zone
            and outlet_url
            and listing.is_url_verified
            and outlet_url.startswith("https://www.zomato.com/")
        ):
            base_url = outlet_url.split("#", 1)[0]
            text_fragment = quote(dish.name.strip(), safe="")
            return {
                "url": f"{base_url}#:~:text={text_fragment}" if text_fragment else base_url,
                "link_precision": "outlet_direct",
                "copy_query": copy_query,
            }
        portal = (
            (listing.city_portal_url or "").strip() if is_same_zone else ""
        ) or f"https://www.zomato.com/{zomato_slug}/order-food-online"
        return {
            "url": portal,
            "link_precision": "city_portal",
            "copy_query": copy_query,
        }

    if app_name == AppName.MAGICPIN:
        outlet_url = (listing.outlet_order_url or "").strip()
        if is_same_zone and outlet_url and listing.is_url_verified:
            return {
                "url": outlet_url,
                "link_precision": "outlet_direct",
                "copy_query": copy_query,
            }
        portal = (
            (listing.city_portal_url or "").strip() if is_same_zone else ""
        ) or (
            "https://magicpin.in/Noida/food-delivery/"
            if is_noida
            else "https://magicpin.in/New-Delhi/food-delivery/"
        )
        return {
            "url": portal,
            "link_precision": "city_portal",
            "copy_query": copy_query,
        }

    if app_name == AppName.EATSURE:
        outlet_url = (listing.outlet_order_url or "").strip()
        if outlet_url and listing.is_url_verified:
            return {
                "url": outlet_url,
                "link_precision": "outlet_direct",
                "copy_query": copy_query,
            }
        portal = (listing.city_portal_url or "").strip() or "https://www.eatsure.com/"
        return {
            "url": portal,
            "link_precision": "city_portal",
            "copy_query": copy_query,
        }

    return {
        "url": listing.deep_link or "",
        "link_precision": "city_portal",
        "copy_query": copy_query,
    }
