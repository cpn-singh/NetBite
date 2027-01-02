from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterable, Optional

from django.db.models import Q, Prefetch
from django.utils import timezone

from comparator.models import AppListing, Coupon, Dish, LocationZone


class PriceSource(ABC):
    """Pluggable read-only data adapter so REST endpoints never scrape in-request."""

    @abstractmethod
    def search_dishes(
        self, query: str = "", locality: str = "", zone_slug: str = ""
    ) -> list[Dish]:
        raise NotImplementedError

    @abstractmethod
    def get_dishes_by_ids(self, dish_ids: Iterable[int]) -> list[Dish]:
        raise NotImplementedError

    @abstractmethod
    def get_active_coupons(
        self,
        app_names: Optional[Iterable[str]] = None,
        zone: Optional[LocationZone] = None,
    ) -> list[Coupon]:
        raise NotImplementedError


class DatabasePriceSource(PriceSource):
    """Default SQLite/ORM-backed PriceSource with prefetched listings."""

    _db_ready = False

    @classmethod
    def _ensure_db_ready(cls) -> None:
        if cls._db_ready:
            return
        from comparator.models import AppListing, Dish, LocationZone, Restaurant

        try:
            # Verify latest schema columns exist and seeded items are up to date
            Dish.objects.values_list("image_url", flat=True).first()
            AppListing.objects.values_list("base_delivery_fee", flat=True).first()
            LocationZone.objects.values_list("slug", flat=True).first()
            has_data = Restaurant.objects.exists()
            missing_seed_images = (
                Dish.objects.filter(name="McSpicy Chicken Burger", image_url="").exists()
                or Dish.objects.filter(name="Gulab Jamun (2 Pcs)", image_url__icontains="1666190094552").exists()
            )
            missing_listing_zones = AppListing.objects.filter(
                dish__name="McSpicy Chicken Burger", zone__isnull=True
            ).exists()
            has_old_links = (
                AppListing.objects.filter(deep_link__icontains="example.com").exists()
                or AppListing.objects.filter(deep_link__icontains="zomato.com/ncr/restaurants").exists()
                or AppListing.objects.filter(deep_link__icontains="magicpin.in/search").exists()
            )
            missing_original_seed = (
                Dish.objects.filter(name="McSpicy Chicken Burger").exists()
                and (
                    not Dish.objects.filter(name="Chole Bhature").exists()
                    or LocationZone.objects.count() < 36
                    or Restaurant.objects.filter(name="Punjabi Angithi").exists()
                )
            )
            if has_data and not missing_seed_images and not missing_listing_zones and not missing_original_seed and not has_old_links:
                cls._db_ready = True
                return
        except Exception:
            pass

        from django.core.management import call_command

        call_command("migrate", interactive=False, verbosity=0)
        if (
            not Restaurant.objects.exists()
            or not LocationZone.objects.exists()
            or Dish.objects.filter(name="McSpicy Chicken Burger", image_url="").exists()
            or Dish.objects.filter(name="Gulab Jamun (2 Pcs)", image_url__icontains="1666190094552").exists()
            or AppListing.objects.filter(
                dish__name="McSpicy Chicken Burger", zone__isnull=True
            ).exists()
            or (
                Dish.objects.filter(name="McSpicy Chicken Burger").exists()
                and (
                    not Dish.objects.filter(name="Chole Bhature").exists()
                    or LocationZone.objects.count() < 36
                    or Restaurant.objects.filter(name="Punjabi Angithi").exists()
                )
            )
            or AppListing.objects.filter(deep_link__icontains="example.com").exists()
            or AppListing.objects.filter(deep_link__icontains="zomato.com/ncr/restaurants").exists()
            or AppListing.objects.filter(deep_link__icontains="magicpin.in/search").exists()
        ):
            call_command("seed_data", verbosity=0)

        # Automatically discover & sync latest offer banners into Coupon / StagingIngestion
        from comparator.services.auto_sync import run_auto_discovery_sync

        run_auto_discovery_sync(force=False)
        cls._db_ready = True

    _PAN_INDIA_PREFIXES = (
        "ap-", "ar-", "as-", "br-", "cg-", "ga-", "gj-", "hr-", "hp-", "jh-",
        "ka-", "kl-", "mp-", "mh-", "mn-", "ml-", "mz-", "nl-", "od-", "pb-",
        "rj-", "sk-", "tn-", "tr-", "up-", "uk-", "wb-", "ut-",
    )

    def _effective_zone_slug(self, zone_slug: str) -> str:
        """
        Use the requested zone if it has explicit AppListing rows; otherwise,
        for Pan-India state/UT zones without local overrides yet, fall back to
        canonical 'delhi-cp' pricing while keeping active_zone & Zomato
        city-portal links mapped to the user's real state/city.
        """
        if not zone_slug or zone_slug.lower() == "all":
            return zone_slug
        clean = zone_slug.strip()
        if AppListing.objects.filter(zone__slug=clean).exists():
            return clean
        if clean.startswith(self._PAN_INDIA_PREFIXES) and LocationZone.objects.filter(slug="delhi-cp").exists():
            return "delhi-cp"
        return clean

    def search_dishes(
        self, query: str = "", locality: str = "", zone_slug: str = ""
    ) -> list[Dish]:
        self._ensure_db_ready()
        eff_zone = self._effective_zone_slug(zone_slug)
        listing_qs = AppListing.objects.select_related("zone").order_by("app_name")
        if eff_zone and eff_zone.lower() != "all":
            listing_qs = listing_qs.filter(zone__slug=eff_zone.strip())

        qs = Dish.objects.select_related("restaurant", "restaurant__zone").prefetch_related(
            Prefetch("listings", queryset=listing_qs)
        )
        if query:
            q_clean = query.strip()
            qs = qs.filter(
                Q(name__icontains=q_clean)
                | Q(category__icontains=q_clean)
                | Q(restaurant__name__icontains=q_clean)
            )
        if eff_zone and eff_zone.lower() != "all":
            qs = qs.filter(listings__zone__slug=eff_zone.strip())
        elif locality and locality.lower() != "all":
            qs = qs.filter(restaurant__locality__iexact=locality.strip())
        return list(qs.distinct()[:2000])

    def get_dishes_by_ids(
        self, dish_ids: Iterable[int], zone_slug: str = ""
    ) -> list[Dish]:
        self._ensure_db_ready()
        ids = list(dish_ids)
        if not ids:
            return []
        eff_zone = self._effective_zone_slug(zone_slug)
        listing_qs = AppListing.objects.select_related("zone").order_by("app_name")
        if eff_zone and eff_zone.lower() != "all":
            listing_qs = listing_qs.filter(zone__slug=eff_zone.strip())
        return list(
            Dish.objects.filter(id__in=ids)
            .select_related("restaurant", "restaurant__zone")
            .prefetch_related(Prefetch("listings", queryset=listing_qs))
        )

    def get_active_coupons(
        self,
        app_names: Optional[Iterable[str]] = None,
        zone: Optional[LocationZone] = None,
    ) -> list[Coupon]:
        now = timezone.now()
        qs = Coupon.objects.filter(is_active=True).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gte=now)
        )
        if zone is not None:
            qs = qs.filter(Q(zone=zone) | Q(zone__isnull=True))
        if app_names:
            qs = qs.filter(app_name__in=list(app_names))
        return list(qs)
