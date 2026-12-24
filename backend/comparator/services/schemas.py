from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel, Field

AppNameLiteral = Literal["ZOMATO", "SWIGGY", "MAGICPIN", "EATSURE"]
CouponScopeLiteral = Literal["PLATFORM", "RESTAURANT", "CATEGORY", "DISH"]
DiscountTypeLiteral = Literal["FLAT", "PERCENT", "FREE_DELIVERY"]


class ExtractedListing(BaseModel):
    app_name: AppNameLiteral
    deep_link: str = ""
    item_base_price: Decimal = Field(..., ge=Decimal("0.00"))
    packaging_charge: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    delivery_fee: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    platform_fee: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    in_stock: bool = True
    is_estimated: bool = False
    confidence: float = Field(..., ge=0.0, le=1.0)


class DetectedCoupon(BaseModel):
    app_name: AppNameLiteral
    code: str = Field(..., min_length=2, max_length=40)
    description: str = Field(..., min_length=3, max_length=300)
    scope: CouponScopeLiteral = "PLATFORM"
    target_name: Optional[str] = None
    excluded_categories: list[str] = Field(default_factory=list)
    discount_type: DiscountTypeLiteral
    discount_value: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    max_discount_cap: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    min_order_value: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    requires_membership: bool = False
    payment_tag: str = ""
    source_url: str = ""
    captured_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    confidence: float = Field(..., ge=0.0, le=1.0)


class BrowserAgentExtraction(BaseModel):
    app_name: AppNameLiteral
    dish_name: str = ""
    restaurant_name: str = ""
    item_base_price: Decimal = Field(..., gt=Decimal("0.00"))
    packaging_charge: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    delivery_fee: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    platform_fee: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    coupon_text: str = ""
    landed_url: str = ""
    confidence: float = Field(..., ge=0.0, le=1.0)
