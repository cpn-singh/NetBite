from django.contrib import admin
from .models import Restaurant, Dish, AppListing, Coupon, StagingIngestion, LocationZone


@admin.register(LocationZone)
class LocationZoneAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "city", "pincode", "zomato_city_slug")
    search_fields = ("name", "slug", "city", "pincode")


@admin.register(Restaurant)
class RestaurantAdmin(admin.ModelAdmin):
    list_display = ("name", "locality", "city", "zone")
    list_filter = ("zone", "city")
    search_fields = ("name", "locality", "city")


@admin.register(Dish)
class DishAdmin(admin.ModelAdmin):
    list_display = ("name", "restaurant", "category", "is_veg")
    list_filter = ("category", "is_veg")
    search_fields = ("name", "restaurant__name")


@admin.register(AppListing)
class AppListingAdmin(admin.ModelAdmin):
    list_display = (
        "dish",
        "app_name",
        "item_base_price",
        "packaging_charge",
        "delivery_fee",
        "platform_fee",
        "in_stock",
        "is_estimated",
        "confidence_score",
        "last_synced",
    )
    list_filter = ("app_name", "in_stock", "is_estimated")
    search_fields = ("dish__name", "dish__restaurant__name")


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "app_name",
        "scope",
        "discount_type",
        "discount_value",
        "max_discount_cap",
        "min_order_value",
        "requires_membership",
        "payment_tag",
        "is_active",
    )
    list_filter = ("app_name", "scope", "discount_type", "requires_membership", "is_active")
    search_fields = ("code", "description")


@admin.register(StagingIngestion)
class StagingIngestionAdmin(admin.ModelAdmin):
    list_display = ("source_type", "app_name", "confidence_score", "status", "created_at")
    list_filter = ("status", "source_type", "app_name")
    readonly_fields = ("created_at",)
