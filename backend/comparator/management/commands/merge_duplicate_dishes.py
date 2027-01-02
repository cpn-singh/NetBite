"""Merge exact-normalized duplicate dishes (case/whitespace/punctuation only)
so Zomato, Swiggy, and Magicpin appear inside the same comparison card.
"""

from __future__ import annotations

import re
from collections import defaultdict

from django.core.management.base import BaseCommand
from django.db import transaction

from comparator.models import AppListing, Dish


def _normalize(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", name.lower())


class Command(BaseCommand):
    help = (
        "Merge single-app duplicate dishes into matching multi-app dishes when "
        "restaurant, veg flag, and alphanumeric-normalized name match identically."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Show what would be merged without modifying the database.",
        )

    def handle(self, *args, **options):
        dry_run: bool = options["dry_run"]

        # Map each dish_id to the set of apps it has listings for
        apps_by_dish: dict[int, set[str]] = defaultdict(set)
        for dish_id, app_name in AppListing.objects.values_list("dish_id", "app_name").distinct():
            apps_by_dish[dish_id].add(app_name)

        dishes = list(Dish.objects.select_related("restaurant").order_by("id"))

        # Group targets: dishes that already have BOTH ZOMATO and SWIGGY (and not MAGICPIN)
        targets: dict[tuple[int, bool, str], Dish] = {}
        for d in dishes:
            apps = apps_by_dish.get(d.id, set())
            if "ZOMATO" in apps and "SWIGGY" in apps and "MAGICPIN" not in apps:
                key = (d.restaurant_id, d.is_veg, _normalize(d.name))
                targets.setdefault(key, d)

        # Find MAGICPIN-only duplicates matching a target identically after normalization
        merges: list[tuple[Dish, Dish]] = []
        for d in dishes:
            apps = apps_by_dish.get(d.id, set())
            if apps == {"MAGICPIN"}:
                key = (d.restaurant_id, d.is_veg, _normalize(d.name))
                target = targets.get(key)
                if target and target.id != d.id:
                    merges.append((d, target))

        if not merges:
            self.stdout.write("No duplicate dishes found to merge.")
            return

        self.stdout.write(f"Found {len(merges)} exact-normalized duplicate dishes to merge:")
        for src, dst in merges:
            self.stdout.write(f"  [{src.restaurant.name}] {src.name!r} -> {dst.name!r}")

        if dry_run:
            self.stdout.write("Dry run complete — no changes made.")
            return

        moved_listings = 0
        removed_dishes = 0
        with transaction.atomic():
            for src, dst in merges:
                existing_zone_ids = list(
                    AppListing.objects.filter(dish=dst, app_name="MAGICPIN").values_list(
                        "zone_id", flat=True
                    )
                )
                if existing_zone_ids:
                    AppListing.objects.filter(
                        dish=src, app_name="MAGICPIN", zone_id__in=existing_zone_ids
                    ).delete()
                moved_listings += AppListing.objects.filter(dish=src).update(dish=dst)
                src.delete()
                removed_dishes += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Merged {removed_dishes} duplicate dishes ({moved_listings} listings moved into 3-way cards)."
            )
        )
