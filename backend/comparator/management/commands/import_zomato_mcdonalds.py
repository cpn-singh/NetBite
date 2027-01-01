import json
from decimal import Decimal
from pathlib import Path

from urllib.parse import quote_plus
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from comparator.models import AppListing, AppName, Dish, LocationZone, Restaurant

DATA_FILE = Path(__file__).resolve().parent.parent.parent / "data" / "zomato_mcdonalds_menu.json"

CATEGORY_FALLBACK_IMAGES = {
    "Burgers": "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?auto=format&fit=crop&w=400&q=80",
    "Meals": "https://images.unsplash.com/photo-1550547660-d9450f859349?auto=format&fit=crop&w=400&q=80",
    "Sandwiches & Wraps": "https://images.unsplash.com/photo-1626700051175-6818013e1d4f?auto=format&fit=crop&w=400&q=80",
    "Snacks": "https://images.unsplash.com/photo-1573080496219-bb080dd4f877?auto=format&fit=crop&w=400&q=80",
    "Desserts": "https://images.unsplash.com/photo-1563805042-7684c019e1cb?auto=format&fit=crop&w=400&q=80",
    "Cafe & Beverages": "https://images.unsplash.com/photo-1541167760496-1628856ab772?auto=format&fit=crop&w=400&q=80",
}


class Command(BaseCommand):
    help = "Import extracted Zomato McDonald's menu products and exact prices into the database."

    def handle(self, *args, **options):
        with DATA_FILE.open("r", encoding="utf-8") as fh:
            data = json.load(fh)

        mcd = Restaurant.objects.filter(name__iexact=data.get("restaurant", "McDonald's")).first()
        if not mcd:
            self.stderr.write(self.style.ERROR("McDonald's restaurant not found. Run seed_data first."))
            return

        zones = list(LocationZone.objects.all())
        now = timezone.now()
        items = data.get("items", [])

        dishes_created = 0
        dishes_updated = 0
        listings_created = 0
        listings_updated = 0

        with transaction.atomic():
            for idx, entry in enumerate(items):
                name = entry["name"].strip()
                category = entry.get("category", "Burgers").strip()
                is_veg = bool(entry.get("is_veg", True))
                price = Decimal(str(entry["price"]))
                query_str = quote_plus(f"{mcd.name} {name}")
                swiggy_url = f"https://www.swiggy.com/search?query={query_str}"

                # Realistic estimated Swiggy base delta (never overwrites verified Swiggy data)
                swiggy_delta = [Decimal("-5.00"), Decimal("0.00"), Decimal("6.00")][idx % 3]
                swiggy_base = max(Decimal("19.00"), price + swiggy_delta)

                dish, d_created = Dish.objects.get_or_create(
                    restaurant=mcd,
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
                            packaging_charge=Decimal("18.00"),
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
                            is_url_verified=True,
                            item_base_price=swiggy_base,
                            packaging_charge=Decimal("15.00"),
                            base_delivery_fee=Decimal("35.00"),
                            delivery_fee=Decimal("35.00"),
                            platform_fee=Decimal("7.00"),
                            in_stock=True,
                            confidence_score=0.70,
                            is_estimated=True,
                            last_synced=now,
                        )
                        listings_created += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Imported {len(items)} Zomato McDonald's items: "
                f"dishes created={dishes_created}, existing={dishes_updated}; "
                f"listings created={listings_created}, updated={listings_updated}."
            )
        )
