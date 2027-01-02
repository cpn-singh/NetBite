import json
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote_plus

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from comparator.models import AppListing, AppName, Dish, LocationZone, Restaurant

DEFAULT_FEES = {
    AppName.ZOMATO: (Decimal("20.00"), Decimal("39.00"), Decimal("8.00")),
    AppName.MAGICPIN: (Decimal("15.00"), Decimal("29.00"), Decimal("4.00")),
    AppName.EATSURE: (Decimal("15.00"), Decimal("0.00"), Decimal("0.00")),
}


def _portal_url_for_app(app_name: str, zone: LocationZone) -> str:
    if app_name == AppName.ZOMATO:
        return f"https://www.zomato.com/{zone.zomato_city_slug}/order-food-online"
    if app_name == AppName.MAGICPIN:
        city_slug = zone.city.split(",")[0].strip().replace(" ", "-")
        return f"https://magicpin.in/{city_slug}/food-delivery/"
    return "https://www.eatsure.com/"


class Command(BaseCommand):
    help = (
        "Fast bulk importer for extracted MAGICPIN, EATSURE, or ZOMATO menu JSON files "
        "(works identically on local SQLite and Neon Postgres)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--app",
            required=True,
            choices=["MAGICPIN", "EATSURE", "ZOMATO"],
            help="Target delivery app name (Swiggy intentionally excluded — live pricing handled separately).",
        )
        parser.add_argument(
            "--file",
            required=True,
            help="Path to extracted JSON menu snapshot.",
        )
        parser.add_argument(
            "--restaurant",
            default="",
            help="Optional restaurant name override (defaults to JSON 'restaurant' field).",
        )

    def handle(self, *args, **options):
        app_name = options["app"].upper()
        json_path = Path(options["file"])
        if not json_path.is_absolute():
            json_path = Path(__file__).resolve().parent.parent.parent.parent / json_path
        if not json_path.exists():
            raise CommandError(f"Menu JSON file not found: {json_path}")

        with json_path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)

        rest_name = (options["restaurant"] or data.get("restaurant", "")).strip()
        if not rest_name:
            raise CommandError("Restaurant name missing in JSON and --restaurant flag.")

        restaurant = Restaurant.objects.filter(name__icontains=rest_name).first()
        if not restaurant:
            raise CommandError(
                f"Restaurant '{rest_name}' not found in DB. Available: "
                + ", ".join(Restaurant.objects.values_list("name", flat=True))
            )

        items = data.get("items", [])
        if not items:
            raise CommandError("JSON contains no 'items'.")

        verified_outlet_url = (data.get("outlet_order_url") or "").strip()
        verified_zone_slug = (data.get("verified_zone_slug") or "").strip()
        # Only populate zones that already have menu listings (Pan-India zones use smart fallback)
        active_zones = list(
            LocationZone.objects.filter(
                id__in=AppListing.objects.values_list("zone_id", flat=True).distinct()
            )
        )
        if not active_zones:
            active_zones = list(LocationZone.objects.all()[:36])

        pkg_fee, del_fee, plat_fee = DEFAULT_FEES[app_name]
        now = timezone.now()

        with transaction.atomic():
            existing_dishes = {
                d.name.strip().lower(): d
                for d in Dish.objects.filter(restaurant=restaurant)
            }
            new_dishes = []
            for entry in items:
                d_name = entry["name"].strip()
                key = d_name.lower()
                if key not in existing_dishes:
                    new_dishes.append(
                        Dish(
                            restaurant=restaurant,
                            name=d_name,
                            category=entry.get("category", "Snacks").strip(),
                            is_veg=bool(entry.get("is_veg", True)),
                            image_url=entry.get("image_url", ""),
                        )
                    )
            if new_dishes:
                Dish.objects.bulk_create(new_dishes, batch_size=500, ignore_conflicts=True)

            dish_map = {
                d.name.strip().lower(): d
                for d in Dish.objects.filter(restaurant=restaurant)
            }

            existing_listings = {
                (l.dish_id, l.zone_id): l
                for l in AppListing.objects.filter(
                    dish__restaurant=restaurant,
                    app_name=app_name,
                )
            }

            to_create = []
            to_update = []
            for entry in items:
                d_name = entry["name"].strip()
                dish = dish_map.get(d_name.lower())
                if not dish:
                    continue
                price = Decimal(str(entry["price"]))
                for z in active_zones:
                    portal_url = _portal_url_for_app(app_name, z)
                    is_verified_zone = bool(
                        verified_outlet_url and verified_zone_slug and z.slug == verified_zone_slug
                    )
                    key = (dish.id, z.id)
                    if key in existing_listings:
                        obj = existing_listings[key]
                        obj.item_base_price = price
                        obj.is_estimated = False
                        obj.confidence_score = 1.0
                        obj.last_synced = now
                        if is_verified_zone:
                            obj.outlet_order_url = verified_outlet_url
                            obj.deep_link = verified_outlet_url
                            obj.is_url_verified = True
                        to_update.append(obj)
                    else:
                        to_create.append(
                            AppListing(
                                dish=dish,
                                zone=z,
                                app_name=app_name,
                                deep_link=verified_outlet_url if is_verified_zone else portal_url,
                                outlet_order_url=verified_outlet_url if is_verified_zone else "",
                                city_portal_url=portal_url,
                                is_url_verified=is_verified_zone,
                                item_base_price=price,
                                packaging_charge=pkg_fee,
                                base_delivery_fee=del_fee,
                                delivery_fee=del_fee,
                                platform_fee=plat_fee,
                                in_stock=True,
                                confidence_score=1.0,
                                is_estimated=False,
                                last_synced=now,
                            )
                        )

            if to_create:
                AppListing.objects.bulk_create(to_create, batch_size=2000, ignore_conflicts=True)
            if to_update:
                AppListing.objects.bulk_update(
                    to_update,
                    [
                        "item_base_price",
                        "is_estimated",
                        "confidence_score",
                        "last_synced",
                        "outlet_order_url",
                        "deep_link",
                        "is_url_verified",
                    ],
                    batch_size=2000,
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"[{app_name}] {restaurant.name}: {len(new_dishes)} new dishes, "
                f"{len(to_create)} listings created, {len(to_update)} updated across {len(active_zones)} zones."
            )
        )
