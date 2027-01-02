import json
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote_plus

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from comparator.models import AppListing, AppName, Dish, LocationZone, Restaurant

DATA_FILE = Path(__file__).resolve().parent.parent.parent / "data" / "zomato_taco_bell_menu.json"

CATEGORY_FALLBACK_IMAGES = {
    "Snacks": "https://images.unsplash.com/photo-1551504734-5ee1c4a1479b?auto=format&fit=crop&w=400&q=80",
    "Meals": "https://images.unsplash.com/photo-1565299585323-38d6b0865b47?auto=format&fit=crop&w=400&q=80",
    "Sandwiches & Wraps": "https://images.unsplash.com/photo-1626700051175-6818013e1d4f?auto=format&fit=crop&w=400&q=80",
    "Biryani & Bowls": "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=400&q=80",
    "Cafe & Beverages": "https://images.unsplash.com/photo-1572490122747-3968b75cc699?auto=format&fit=crop&w=400&q=80",
    "Desserts": "https://images.unsplash.com/photo-1587314168485-3236d6710814?auto=format&fit=crop&w=400&q=80",
}


class Command(BaseCommand):
    help = "Import Zmenu-extracted Zomato Taco Bell menu products and exact prices into the database."

    def handle(self, *args, **options):
        with DATA_FILE.open("r", encoding="utf-8") as fh:
            data = json.load(fh)

        tb = Restaurant.objects.filter(name__icontains="Taco Bell").first()
        if not tb:
            self.stderr.write(self.style.ERROR("Taco Bell restaurant not found. Run seed_data first."))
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
                category = entry.get("category", "Snacks").strip()
                is_veg = bool(entry.get("is_veg", True))
                price = Decimal(str(entry["price"]))
                query_str = quote_plus(f"{tb.name} {name}")
                swiggy_url = f"https://www.swiggy.com/search?query={query_str}"

                # Realistic estimated Swiggy base delta (never overwrites verified Swiggy data)
                swiggy_delta = [Decimal("-5.00"), Decimal("0.00"), Decimal("6.00")][idx % 3]
                swiggy_base = max(Decimal("1.00"), price + swiggy_delta)

                dish, d_created = Dish.objects.get_or_create(
                    restaurant=tb,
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
                f"Taco Bell import complete: {dishes_created} dishes created, {dishes_updated} updated | "
                f"{listings_created} Zomato listings created, {listings_updated} updated | "
                f"{swiggy_created} estimated Swiggy listings created."
            )
        )
