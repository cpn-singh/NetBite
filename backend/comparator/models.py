from decimal import Decimal
from django.db import models
from django.utils import timezone


class AppName(models.TextChoices):
    ZOMATO = "ZOMATO", "Zomato"
    SWIGGY = "SWIGGY", "Swiggy"
    MAGICPIN = "MAGICPIN", "Magicpin (ONDC)"
    EATSURE = "EATSURE", "EatSure"


class LocationZone(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=120)
    city = models.CharField(max_length=80)
    pincode = models.CharField(max_length=10)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    zomato_city_slug = models.CharField(max_length=50, default="ncr")

    class Meta:
        ordering = ["city", "name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.pincode})"


class Restaurant(models.Model):
    zone = models.ForeignKey(
        LocationZone,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="restaurants",
    )
    name = models.CharField(max_length=200)
    locality = models.CharField(max_length=120, db_index=True)
    city = models.CharField(max_length=100, default="Delhi NCR")
    latitude = models.FloatField(default=28.6139)
    longitude = models.FloatField(default=77.2090)

    class Meta:
        ordering = ["name", "locality"]

    def __str__(self) -> str:
        return f"{self.name} ({self.locality})"


class Dish(models.Model):
    restaurant = models.ForeignKey(
        Restaurant, on_delete=models.CASCADE, related_name="dishes"
    )
    name = models.CharField(max_length=200, db_index=True)
    category = models.CharField(max_length=100, db_index=True)
    is_veg = models.BooleanField(default=True)
    image_url = models.URLField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Dishes"

    def __str__(self) -> str:
        return f"{self.name} - {self.restaurant.name}"


class AppListing(models.Model):
    dish = models.ForeignKey(
        Dish, on_delete=models.CASCADE, related_name="listings"
    )
    zone = models.ForeignKey(
        LocationZone,
        related_name="listings",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    app_name = models.CharField(max_length=20, choices=AppName.choices, db_index=True)
    deep_link = models.URLField(max_length=500, blank=True, default="")
    outlet_order_url = models.URLField(max_length=500, blank=True, default="")
    city_portal_url = models.URLField(max_length=500, blank=True, default="")
    is_url_verified = models.BooleanField(default=False)
    item_base_price = models.DecimalField(max_digits=10, decimal_places=2)
    packaging_charge = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    base_delivery_fee = models.DecimalField(
        max_digits=6, decimal_places=2, default=Decimal("0.00")
    )
    delivery_fee = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    platform_fee = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    in_stock = models.BooleanField(default=True)
    confidence_score = models.FloatField(default=1.0)
    is_estimated = models.BooleanField(default=False)
    last_synced = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["dish", "app_name", "zone"],
                name="unique_dish_app_zone_listing",
            )
        ]
        ordering = ["app_name", "item_base_price"]

    def __str__(self) -> str:
        return f"{self.dish.name} on {self.app_name} (₹{self.item_base_price})"


class CouponScope(models.TextChoices):
    PLATFORM = "PLATFORM", "Platform-wide"
    RESTAURANT = "RESTAURANT", "Restaurant-specific"
    CATEGORY = "CATEGORY", "Category-specific"
    DISH = "DISH", "Dish-specific"


class DiscountType(models.TextChoices):
    FLAT = "FLAT", "Flat Amount"
    PERCENT = "PERCENT", "Percentage"
    FREE_DELIVERY = "FREE_DELIVERY", "Free Delivery"


class Coupon(models.Model):
    app_name = models.CharField(max_length=20, choices=AppName.choices, db_index=True)
    zone = models.ForeignKey(
        LocationZone,
        related_name="coupons",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    restaurant = models.ForeignKey(
        Restaurant,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="coupons",
    )
    code = models.CharField(max_length=64, db_index=True)
    description = models.CharField(max_length=300)
    scope = models.CharField(
        max_length=20, choices=CouponScope.choices, default=CouponScope.PLATFORM
    )
    target_name = models.CharField(max_length=200, null=True, blank=True)
    discount_type = models.CharField(max_length=20, choices=DiscountType.choices)
    discount_value = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    max_discount_cap = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    min_order_value = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    requires_membership = models.BooleanField(default=False)
    payment_tag = models.CharField(max_length=32, blank=True, default="")
    excluded_categories = models.JSONField(default=list, blank=True)
    source_url = models.URLField(max_length=500, blank=True, default="")
    captured_at = models.DateTimeField(default=timezone.now)
    confidence_score = models.FloatField(default=1.0)
    is_estimated = models.BooleanField(default=False)
    expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["app_name", "code"]

    def __str__(self) -> str:
        return f"[{self.app_name}] {self.code}"


class StagingStatus(models.TextChoices):
    PENDING = "PENDING", "Pending Review"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"


class StagingIngestion(models.Model):
    source_type = models.CharField(max_length=32, default="COUPON")
    app_name = models.CharField(
        max_length=20, choices=AppName.choices, blank=True, default=""
    )
    raw_text = models.TextField(blank=True, default="")
    raw_payload = models.JSONField(default=dict, blank=True)
    confidence_score = models.FloatField(default=0.0)
    status = models.CharField(
        max_length=20, choices=StagingStatus.choices, default=StagingStatus.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.source_type} ({self.status}, conf={self.confidence_score:.2f})"
