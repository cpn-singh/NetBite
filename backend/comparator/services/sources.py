from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterable, Optional

from django.db.models import Q, Prefetch
from django.utils import timezone

from comparator.models import AppListing, Coupon, Dish


class PriceSource(ABC):
    """Pluggable read-only data adapter so REST endpoints never scrape in-request."""

    @abstractmethod
    def search_dishes(self, query: str = "", locality: str = "") -> list[Dish]:
        raise NotImplementedError

    @abstractmethod
    def get_dishes_by_ids(self, dish_ids: Iterable[int]) -> list[Dish]:
        raise NotImplementedError

    @abstractmethod
    def get_active_coupons(self, app_names: Optional[Iterable[str]] = None) -> list[Coupon]:
        raise NotImplementedError


class DatabasePriceSource(PriceSource):
    """Default SQLite/ORM-backed PriceSource with prefetched listings."""

    _db_ready = False

    @classmethod
    def _ensure_db_ready(cls) -> None:
        if cls._db_ready:
            return
        from comparator.models import AppListing, Dish, Restaurant

        try:
            # Verify latest schema column (image_url) exists and seeded items have images & real links
            Dish.objects.values_list("image_url", flat=True).first()
            has_data = Restaurant.objects.exists()
            missing_seed_images = Dish.objects.filter(
                name="McSpicy Chicken Burger", image_url=""
            ).exists()
            has_old_links = (
                AppListing.objects.filter(deep_link__icontains="example.com").exists()
                or AppListing.objects.filter(deep_link__icontains="zomato.com/ncr/restaurants").exists()
                or AppListing.objects.filter(deep_link__icontains="magicpin.in/search").exists()
            )
            if has_data and not missing_seed_images and not has_old_links:
                cls._db_ready = True
                return
        except Exception:
            pass

        from django.core.management import call_command

        call_command("migrate", interactive=False, verbosity=0)
        if (
            not Restaurant.objects.exists()
            or Dish.objects.filter(name="McSpicy Chicken Burger", image_url="").exists()
            or AppListing.objects.filter(deep_link__icontains="example.com").exists()
            or AppListing.objects.filter(deep_link__icontains="zomato.com/ncr/restaurants").exists()
            or AppListing.objects.filter(deep_link__icontains="magicpin.in/search").exists()
        ):
            call_command("seed_data", verbosity=0)

        # Automatically discover & sync latest offer banners into Coupon / StagingIngestion
        from comparator.services.auto_sync import run_auto_discovery_sync

        run_auto_discovery_sync(force=False)
        cls._db_ready = True

    def search_dishes(self, query: str = "", locality: str = "") -> list[Dish]:
        self._ensure_db_ready()
        qs = Dish.objects.select_related("restaurant").prefetch_related(
            Prefetch("listings", queryset=AppListing.objects.order_by("app_name"))
        )
        if query:
            q_clean = query.strip()
            qs = qs.filter(
                Q(name__icontains=q_clean)
                | Q(category__icontains=q_clean)
                | Q(restaurant__name__icontains=q_clean)
            )
        if locality and locality.lower() != "all":
            qs = qs.filter(restaurant__locality__iexact=locality.strip())
        return list(qs.distinct()[:25])

    def get_dishes_by_ids(self, dish_ids: Iterable[int]) -> list[Dish]:
        self._ensure_db_ready()
        ids = list(dish_ids)
        if not ids:
            return []
        return list(
            Dish.objects.filter(id__in=ids)
            .select_related("restaurant")
            .prefetch_related("listings")
        )

    def get_active_coupons(self, app_names: Optional[Iterable[str]] = None) -> list[Coupon]:
        now = timezone.now()
        qs = Coupon.objects.filter(is_active=True).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gte=now)
        )
        if app_names:
            qs = qs.filter(app_name__in=list(app_names))
        return list(qs)
