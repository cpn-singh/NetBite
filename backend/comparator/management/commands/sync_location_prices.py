from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from comparator.models import AppListing, Coupon, Dish, LocationZone
from comparator.services.price_adapter import PriceSourceAdapter


class Command(BaseCommand):
    help = "Sync cached AppListing and Coupon rows for a specific LocationZone."

    def add_arguments(self, parser):
        parser.add_argument("--zone", required=True, help="LocationZone slug (e.g. noida-sec-62)")
        parser.add_argument("--ttl", type=int, default=30, help="Cache TTL in minutes (default: 30)")
        parser.add_argument("--force", action="store_true", help="Force refresh even if within TTL")

    def handle(self, *args, **options):
        zone_slug = options["zone"].strip()
        ttl_mins = options["ttl"]
        force = options["force"]

        zone = LocationZone.objects.filter(slug=zone_slug).first()
        if zone is None:
            raise CommandError(f"Unknown LocationZone slug: {zone_slug}")

        now = timezone.now()
        existing = AppListing.objects.filter(zone=zone)
        oldest = existing.order_by("last_synced").values_list("last_synced", flat=True).first()

        if not force and existing.exists() and oldest and (now - oldest) < timedelta(minutes=ttl_mins):
            self.stdout.write(
                self.style.SUCCESS(
                    f"Zone '{zone.slug}' is fresh (oldest sync {oldest.isoformat()} < {ttl_mins}m TTL)."
                )
            )
            return

        payload = PriceSourceAdapter.fetch(zone)
        dishes_by_name = {d.name.lower(): d for d in Dish.objects.all()}
        listings_updated = 0
        coupons_updated = 0

        with transaction.atomic():
            for row in payload.get("listings", []):
                dish = dishes_by_name.get(str(row.get("dish_name", "")).strip().lower())
                app_name = str(row.get("app_name", "")).strip().upper()
                if not dish or not app_name:
                    continue

                # Preserve existing outlet_order_url and is_url_verified flags
                existing_listing = AppListing.objects.filter(
                    dish=dish, app_name=app_name, zone=zone
                ).first()

                defaults = {
                    "item_base_price": Decimal(str(row["item_base_price"])),
                    "packaging_charge": Decimal(str(row.get("packaging_charge", "0.00"))),
                    "base_delivery_fee": Decimal(str(row.get("base_delivery_fee", row.get("delivery_fee", "0.00")))),
                    "delivery_fee": Decimal(str(row.get("delivery_fee", "0.00"))),
                    "platform_fee": Decimal(str(row.get("platform_fee", "0.00"))),
                    "is_estimated": bool(row.get("is_estimated", False)),
                    "last_synced": now,
                }
                if existing_listing:
                    for k, v in defaults.items():
                        setattr(existing_listing, k, v)
                    existing_listing.save()
                else:
                    AppListing.objects.create(
                        dish=dish,
                        zone=zone,
                        app_name=app_name,
                        is_url_verified=False,
                        **defaults,
                    )
                listings_updated += 1

            for c in payload.get("coupons", []):
                app_name = str(c.get("app_name", "")).strip().upper()
                code = str(c.get("code", "")).strip().upper()
                if not app_name or not code:
                    continue
                Coupon.objects.update_or_create(
                    app_name=app_name,
                    code=code,
                    zone=zone,
                    defaults={
                        "description": str(c.get("description", code)),
                        "scope": str(c.get("scope", "PLATFORM")),
                        "discount_type": str(c.get("discount_type", "FLAT")),
                        "discount_value": Decimal(str(c.get("discount_value", "0.00"))),
                        "max_discount_cap": (
                            Decimal(str(c["max_discount_cap"]))
                            if c.get("max_discount_cap") is not None
                            else None
                        ),
                        "min_order_value": Decimal(str(c.get("min_order_value", "0.00"))),
                        "is_active": True,
                        "captured_at": now,
                    },
                )
                coupons_updated += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Synced zone '{zone.slug}': {listings_updated} listings, {coupons_updated} coupons."
            )
        )
