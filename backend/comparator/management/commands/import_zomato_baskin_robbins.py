import json
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote_plus

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from comparator.models import AppListing, AppName, Dish, LocationZone, Restaurant

DATA_FILE = Path(__file__).resolve().parent.parent.parent / "data" / "zomato_baskin_robbins_menu.json"

CATEGORY_FALLBACK_IMAGES = {
    "Desserts": "https://images.unsplash.com/photo-1563805042-7684c019e1cb?auto=format&fit=crop&w=400&q=80",
    "Cafe & Beverages": "https://images.unsplash.com/photo-1572490122747-3968b75cc699?auto=format&fit=crop&w=400&q=80",
}


class Command(BaseCommand):
    help = "Import Zmenu-extracted Zomato Baskin Robbins menu products and exact prices into the database."

    def handle(self, *args, **options):
        with DATA_FILE.open("r", encoding="utf-8") as fh:
            data = json.load(fh)

        br = Restaurant.objects.filter(name__icontains="Baskin").first()
        if not br:
            self.stderr.write(self.style.ERROR("Baskin Robbins restaurant not found. Run seed_data first."))
            return

        verified_outlet_url = data.get("outlet_order_url", "")
        verified_zone_slug = data.get("verified_zone_slug", "delhi-cp")

        zones = list(LocationZone.objects.all())
        now = timezone.now()
        items = data.get("items", [])

        dishes_created = 0
        dishes_updated = 0
        listings_created = 0
        listings_updated = 0
        swiggy_created = 0

        with transaction.atomic():
            for idx, entry in enumerate(items):
                name = entry["name"].strip()
                category = entry.get("category", "Desserts").strip()
                is_veg = bool(entry.get("is_veg", True))
                price = Decimal(str(entry["price"]))
                query_str = quote_plus(f"{br.name} {name}")
                swiggy_url = f"https://www.swiggy.com/search?query={query_str}"

                swiggy_delta = [Decimal("-5.00"), Decimal("0.00"), Decimal("6.00")][idx % 3]
                swiggy_base = max(Decimal("19.00"), price + swiggy_delta)

                dish, d_created = Dish.objects.get_or_create(
                    restaurant=br,
                    name=name,
                    defaults={
                        "category": category,
                        "is_veg": is_veg,
                        "image_url": CATEGORY_FALLBACK_IMAGES.get(category, ""),
                    },
                )
                if d_created:
                    dishes_created += 1
                else:
                    dishes_updated += 1

                for z in zones:
                    portal_url = f"https://www.zomato.com/{z.zomato_city_slug}/order-food-online"
                    is_cp = z.slug == verified_zone_slug and bool(verified_outlet_url)
                    existing = AppListing.objects.filter(
                        dish=dish, app_name=AppName.ZOMATO, zone=z
                    ).first()
                    if existing:
                        existing.item_base_price = price
                        existing.is_estimated = False
                        existing.confidence_score = 1.0
                        existing.last_synced = now
                        update_fields = [
                            "item_base_price",
                            "is_estimated",
                            "confidence_score",
                            "last_synced",
                        ]
                        if is_cp:
                            existing.outlet_order_url = verified_outlet_url
                            existing.is_url_verified = True
                            update_fields.extend(["outlet_order_url", "is_url_verified"])
                        existing.save(update_fields=update_fields)
                        listings_updated += 1
                    else:
                        AppListing.objects.create(
                            dish=dish,
                            zone=z,
                            app_name=AppName.ZOMATO,
                            deep_link=verified_outlet_url if is_cp else portal_url,
                            outlet_order_url=verified_outlet_url if is_cp else "",
                            city_portal_url=portal_url,
                            is_url_verified=is_cp,
                            item_base_price=price,
                            packaging_charge=Decimal("20.00"),
                            base_delivery_fee=Decimal("39.00"),
                            delivery_fee=Decimal("39.00"),
                            platform_fee=Decimal("8.00"),
                            in_stock=True,
                            confidence_score=1.0,
                            is_estimated=False,
                            last_synced=now,
                        )
                        listings_created += 1

                    existing_swiggy = AppListing.objects.filter(
                        dish=dish, app_name=AppName.SWIGGY, zone=z
                    ).first()
                    if existing_swiggy is None:
                        AppListing.objects.create(
                            dish=dish,
                            zone=z,
                            app_name=AppName.SWIGGY,
                            deep_link=swiggy_url,
                            city_portal_url="https://www.swiggy.com/",
                            is_url_verified=False,
                            item_base_price=swiggy_base,
                            packaging_charge=Decimal("18.00"),
                            base_delivery_fee=Decimal("42.00"),
                            delivery_fee=Decimal("42.00"),
                            platform_fee=Decimal("10.00"),
                            in_stock=True,
                            confidence_score=0.70,
                            is_estimated=True,
                            last_synced=now,
                        )
                        swiggy_created += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Baskin Robbins import complete: {dishes_created} dishes created, {dishes_updated} updated | "
                f"{listings_created} Zomato listings created, {listings_updated} updated | "
                f"{swiggy_created} estimated Swiggy listings created."
            )
        )
