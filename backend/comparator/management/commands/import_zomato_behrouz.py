import json
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote_plus

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from comparator.models import AppListing, AppName, Dish, LocationZone, Restaurant

DATA_FILE = Path(__file__).resolve().parent.parent.parent / "data" / "zomato_behrouz_menu.json"

CATEGORY_FALLBACK_IMAGES = {
    "Biryani": "/beh/classic-lazeez-bhuna-murgh-biryani.jpg",
    "Meals": "/beh/lazeez-bhuna-murgh-biryani-thali-with-kebabs.jpg",
    "Main Course": "/beh/paneer-lababdar.jpg",
    "Sandwiches & Wraps": "/beh/chicken-tikka-kathi-roll.jpg",
    "Snacks": "/beh/dahi-labneh-kebab.jpg",
    "Desserts": "/beh/gulab-jamun-pack-of-2.jpg",
    "Cafe & Beverages": "/beh/ayran-buttermilk.jpg",
}


class Command(BaseCommand):
    help = "Import extracted Zomato Behrouz Biryani menu products and exact prices into the database."

    def handle(self, *args, **options):
        with DATA_FILE.open("r", encoding="utf-8") as fh:
            data = json.load(fh)

        beh = Restaurant.objects.filter(name__iexact=data.get("restaurant", "Behrouz Biryani")).first()
        if not beh:
            self.stderr.write(self.style.ERROR("Behrouz Biryani restaurant not found. Run seed_data first."))
            return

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
                category = entry.get("category", "Biryani").strip()
                is_veg = bool(entry.get("is_veg", False))
                price = Decimal(str(entry["price"]))
                query_str = quote_plus(f"{beh.name} {name}")
                swiggy_url = f"https://www.swiggy.com/search?query={query_str}"

                swiggy_delta = [Decimal("-5.00"), Decimal("0.00"), Decimal("6.00")][idx % 3]
                swiggy_base = max(Decimal("19.00"), price + swiggy_delta)

                dish, d_created = Dish.objects.get_or_create(
                    restaurant=beh,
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
                    existing = AppListing.objects.filter(
                        dish=dish, app_name=AppName.ZOMATO, zone=z
                    ).first()
                    if existing:
                        existing.item_base_price = price
                        existing.is_estimated = False
                        existing.confidence_score = 1.0
                        existing.last_synced = now
                        existing.save(
                            update_fields=[
                                "item_base_price",
                                "is_estimated",
                                "confidence_score",
                                "last_synced",
                            ]
                        )
                        listings_updated += 1
                    else:
                        AppListing.objects.create(
                            dish=dish,
                            zone=z,
                            app_name=AppName.ZOMATO,
                            deep_link=portal_url,
                            city_portal_url=portal_url,
                            is_url_verified=False,
                            item_base_price=price,
                            packaging_charge=Decimal("25.00"),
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
                            packaging_charge=Decimal("22.00"),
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
                f"Behrouz Biryani import complete: {dishes_created} dishes created, {dishes_updated} updated | "
                f"{listings_created} Zomato listings created, {listings_updated} updated | "
                f"{swiggy_created} estimated Swiggy listings created."
            )
        )
