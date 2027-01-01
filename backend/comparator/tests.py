from datetime import timedelta
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone

from .pricing import (
    CustomCouponInput,
    calculate_coupon_discount,
    evaluate_best_checkout,
    filter_eligible_coupons,
)


class PricingEngineTests(TestCase):
    def test_membership_waiver_above_199_and_gst(self):
        # item=250, packaging=20, delivery=40, platform=6
        # Without membership: food=270*0.05=13.50, service=46*0.18=8.28 => 270+46+13.50+8.28 = 337.78
        res_no_mem = evaluate_best_checkout(
            item_total=Decimal("250.00"),
            packaging=Decimal("20.00"),
            delivery_fee=Decimal("40.00"),
            platform_fee=Decimal("6.00"),
            coupons=[],
            has_membership=False,
        )
        self.assertEqual(res_no_mem["effective_delivery_fee"], 40.0)
        self.assertEqual(res_no_mem["food_gst"], 13.5)
        self.assertEqual(res_no_mem["service_gst"], 8.28)
        self.assertEqual(res_no_mem["final_price"], 337.78)

        # With membership (>=199): delivery=0, service=6*0.18=1.08 => 270+6+13.50+1.08 = 290.58
        res_mem = evaluate_best_checkout(
            item_total=Decimal("250.00"),
            packaging=Decimal("20.00"),
            delivery_fee=Decimal("40.00"),
            platform_fee=Decimal("6.00"),
            coupons=[],
            has_membership=True,
        )
        self.assertTrue(res_mem["membership_waiver_applied"])
        self.assertEqual(res_mem["effective_delivery_fee"], 0.0)
        self.assertEqual(res_mem["service_gst"], 1.08)
        self.assertEqual(res_mem["final_price"], 290.58)

    def test_best_coupon_and_next_best_nudge(self):
        coupons = [
            CustomCouponInput(
                code="TRYNEW",
                discount_type="PERCENT",
                discount_value=Decimal("50"),
                max_discount_cap=Decimal("80"),
                min_order_value=Decimal("159"),
            ),
            CustomCouponInput(
                code="SWIGGYIT",
                discount_type="FLAT",
                discount_value=Decimal("120"),
                min_order_value=Decimal("249"),
            ),
        ]
        res = evaluate_best_checkout(
            item_total=Decimal("210.00"),
            packaging=Decimal("15.00"),
            delivery_fee=Decimal("35.00"),
            platform_fee=Decimal("5.00"),
            coupons=coupons,
            has_membership=False,
        )
        self.assertEqual(res["applied_coupon"]["code"], "TRYNEW")
        self.assertEqual(res["coupon_discount"], 80.0)
        self.assertIsNotNone(res["next_best_coupon"])
        self.assertEqual(res["next_best_coupon"]["code"], "SWIGGYIT")
        self.assertEqual(res["next_best_coupon"]["amount_needed"], 39.0)
        self.assertIn("Add ₹39 more to unlock ₹120 off with SWIGGYIT", res["next_best_coupon"]["message"])

    def test_expired_and_payment_filtered_coupons(self):
        now = timezone.now()
        coupons = [
            CustomCouponInput(
                code="EXPIRED",
                discount_value=Decimal("100"),
                expires_at=now - timedelta(days=1),
            ),
            CustomCouponInput(
                code="HDFC100",
                discount_value=Decimal("100"),
                payment_tag="HDFC",
            ),
        ]
        elig_upi = filter_eligible_coupons(coupons, "Biryani", "Biryani", False, "UPI", now=now)
        self.assertEqual(len(elig_upi), 0)

        elig_hdfc = filter_eligible_coupons(coupons, "Biryani", "Biryani", False, "HDFC", now=now)
        self.assertEqual([c.code for c in elig_hdfc], ["HDFC100"])


class ApiEndpointTests(TestCase):
    def setUp(self):
        from comparator.models import AppListing, AppName, Coupon, Dish, Restaurant

        self.rest = Restaurant.objects.create(name="Test Kitchen", locality="Connaught Place")
        self.dish = Dish.objects.create(
            restaurant=self.rest, name="Paneer Tikka", category="Main Course", is_veg=True
        )
        AppListing.objects.create(
            dish=self.dish,
            app_name=AppName.ZOMATO,
            item_base_price=Decimal("250.00"),
            packaging_charge=Decimal("20.00"),
            delivery_fee=Decimal("40.00"),
            platform_fee=Decimal("8.00"),
        )
        AppListing.objects.create(
            dish=self.dish,
            app_name=AppName.MAGICPIN,
            item_base_price=Decimal("220.00"),
            packaging_charge=Decimal("15.00"),
            delivery_fee=Decimal("25.00"),
            platform_fee=Decimal("3.00"),
        )
        Coupon.objects.create(
            app_name=AppName.ZOMATO,
            code="Z100",
            description="Flat 100 off above 249",
            discount_type="FLAT",
            discount_value=Decimal("100.00"),
            min_order_value=Decimal("249.00"),
        )

    def test_compare_and_cart_and_ingest(self):
        resp = self.client.get("/api/compare/?q=Paneer&zomato_gold=true")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["count"], 1)
        apps = data["results"][0]["apps"]
        self.assertEqual(apps[0]["app_name"], "ZOMATO")
        self.assertTrue(apps[0]["membership_waiver_applied"])

        cart_resp = self.client.post(
            "/api/compare-cart/",
            data={
                "items": [{"dish_id": self.dish.id, "quantity": 2}],
                "zomato_gold": False,
                "custom_coupon": {"app_name": "MAGICPIN", "code": "VIP200", "flat_discount": 200},
            },
            content_type="application/json",
        )
        self.assertEqual(cart_resp.status_code, 200)
        cart_data = cart_resp.json()
        self.assertEqual(cart_data["apps"][0]["app_name"], "MAGICPIN")
        self.assertEqual(cart_data["apps"][0]["applied_coupon"]["code"], "VIP200")

        ingest_resp = self.client.post(
            "/api/ingest/promo/",
            data={
                "app_name": "SWIGGY",
                "raw_text": "50% OFF up to ₹100 | Use TRYNEW above ₹159",
            },
            content_type="application/json",
        )
        self.assertEqual(ingest_resp.status_code, 201)
        self.assertEqual(ingest_resp.json()["routed_to"], "LIVE")
        self.assertEqual(ingest_resp.json()["detected"]["code"], "TRYNEW")

        low_conf_resp = self.client.post(
            "/api/ingest/promo/",
            data={"app_name": "ZOMATO", "raw_text": "Special weekend offer"},
            content_type="application/json",
        )
        self.assertEqual(low_conf_resp.status_code, 202)
        self.assertEqual(low_conf_resp.json()["routed_to"], "STAGING")

        ai_resp = self.client.post(
            "/api/ai/sync-price/",
            data={
                "dish_id": self.dish.id,
                "app_name": "ZOMATO",
                "raw_text": "Item ₹265, Packaging ₹22, Delivery ₹35, Platform fee ₹9",
            },
            content_type="application/json",
        )
        self.assertEqual(ai_resp.status_code, 200)
        self.assertEqual(ai_resp.json()["routed_to"], "LIVE")
        self.assertEqual(float(ai_resp.json()["extracted"]["item_base_price"]), 265.0)

    def test_coupon_exclusions_and_dish_scope(self):
        from comparator.services.ingestion import parse_promo_text_to_coupon

        excl_coupon = parse_promo_text_to_coupon(
            "Flat ₹120 OFF on orders above ₹299 | Code SAVE120 | Not valid on beverages & desserts",
            "SWIGGY",
        )
        self.assertEqual(excl_coupon.code, "SAVE120")
        self.assertIn("Cafe & Beverages", excl_coupon.excluded_categories)
        self.assertIn("Desserts", excl_coupon.excluded_categories)

        # Should NOT apply to Beverages
        elig_bev = filter_eligible_coupons([excl_coupon], "Caffe Latte", "Cafe & Beverages", False)
        self.assertEqual(len(elig_bev), 0)

        # SHOULD apply to Burgers
        elig_burger = filter_eligible_coupons([excl_coupon], "Chicken Whopper", "Burgers", False)
        self.assertEqual(len(elig_burger), 1)

        # Dish-specific coupon
        dish_coupon = parse_promo_text_to_coupon(
            "Gold Exclusive: Valid only on Chicken Whopper | Flat ₹75 OFF above ₹199 | Use WHOPPER75 via UPI",
            "ZOMATO",
        )
        self.assertEqual(dish_coupon.scope, "DISH")
        self.assertEqual(dish_coupon.target_name, "Chicken Whopper")
        self.assertTrue(dish_coupon.requires_membership)
        self.assertEqual(dish_coupon.payment_tag, "UPI")

        cron_resp = self.client.get("/api/cron/sync-offers/")
        self.assertEqual(cron_resp.status_code, 200)
        self.assertGreaterEqual(cron_resp.json()["live_updated"], 4)

    def test_link_resolver_precision_and_unverified_guard(self):
        from comparator.models import AppListing, AppName
        from comparator.services.link_resolver import (
            resolve_listing_url,
            validate_zomato_outlet_url,
        )

        self.assertTrue(
            validate_zomato_outlet_url("https://www.zomato.com/ncr/mcdonalds-cp/order")
        )
        self.assertFalse(validate_zomato_outlet_url("https://www.zomato.com/ncr/order"))
        self.assertFalse(validate_zomato_outlet_url("https://evil.com/ncr/x/order"))

        z_listing = AppListing.objects.get(dish=self.dish, app_name=AppName.ZOMATO)
        z_listing.outlet_order_url = "https://www.zomato.com/ncr/test-kitchen-cp/order"
        z_listing.is_url_verified = False
        z_listing.save()

        res_unverified = resolve_listing_url(z_listing, self.rest, self.dish)
        self.assertEqual(res_unverified["link_precision"], "city_portal")
        self.assertEqual(res_unverified["url"], "https://www.zomato.com/ncr/order-food-online")

        z_listing.is_url_verified = True
        z_listing.save()
        res_verified = resolve_listing_url(z_listing, self.rest, self.dish)
        self.assertEqual(res_verified["link_precision"], "outlet_direct")
        self.assertEqual(
            res_verified["url"],
            "https://www.zomato.com/ncr/test-kitchen-cp/order#:~:text=Paneer%20Tikka",
        )

    def test_location_zone_and_gps_matching(self):
        from comparator.models import AppListing, LocationZone

        noida_zone = LocationZone.objects.create(
            slug="noida-sec-62",
            name="Noida Sector 62",
            city="Noida",
            pincode="201309",
            latitude=Decimal("28.627900"),
            longitude=Decimal("77.364900"),
            zomato_city_slug="noida",
        )
        cp_zone = LocationZone.objects.create(
            slug="delhi-cp",
            name="Connaught Place",
            city="Delhi",
            pincode="110001",
            latitude=Decimal("28.631500"),
            longitude=Decimal("77.216700"),
            zomato_city_slug="ncr",
        )
        self.rest.zone = cp_zone
        self.rest.save()

        # Link existing Test Kitchen listings to cp_zone
        AppListing.objects.filter(dish=self.dish).update(zone=cp_zone)

        loc_resp = self.client.get("/api/locations/")
        self.assertEqual(loc_resp.status_code, 200)
        self.assertEqual(loc_resp.json()["count"], 2)

        # GPS near Noida Sector 62 should resolve active_zone to noida-sec-62
        resp = self.client.get("/api/compare/?lat=28.628&lng=77.365")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["active_zone"]["slug"], noida_zone.slug)
        self.assertEqual(resp.json()["count"], 0)

        # GPS near Connaught Place should resolve active_zone to delhi-cp and return Test Kitchen
        resp_cp = self.client.get("/api/compare/?lat=28.631&lng=77.217")
        self.assertEqual(resp_cp.status_code, 200)
        self.assertEqual(resp_cp.json()["active_zone"]["slug"], cp_zone.slug)
        self.assertEqual(resp_cp.json()["count"], 1)

    def test_browser_worker_pydantic_validation_and_staging_routing(self):
        from comparator.models import AppListing, AppName, LocationZone, StagingIngestion
        from comparator.services.browser_worker import validate_and_persist_browser_result

        zone = LocationZone.objects.create(
            slug="delhi-cp",
            name="Connaught Place",
            city="Delhi",
            pincode="110001",
            latitude=Decimal("28.631500"),
            longitude=Decimal("77.216700"),
            zomato_city_slug="ncr",
        )
        AppListing.objects.filter(dish=self.dish).update(zone=zone)

        # 1. Negative/zero price -> StagingIngestion
        bad_res = validate_and_persist_browser_result(
            dish=self.dish,
            zone=zone,
            app_name=AppName.ZOMATO,
            raw_result={"item_base_price": 0, "confidence": 0.9},
        )
        self.assertEqual(bad_res["routed_to"], "STAGING")
        self.assertEqual(StagingIngestion.objects.filter(source_type="BROWSER_LISTING").count(), 1)

        # 2. Low confidence (< 0.75) -> StagingIngestion
        low_res = validate_and_persist_browser_result(
            dish=self.dish,
            zone=zone,
            app_name=AppName.ZOMATO,
            raw_result={"item_base_price": "260.00", "confidence": 0.60},
        )
        self.assertEqual(low_res["routed_to"], "STAGING")

        # 3. High confidence with invalid Zomato URL -> LIVE price update, but is_url_verified=False
        unverified_res = validate_and_persist_browser_result(
            dish=self.dish,
            zone=zone,
            app_name=AppName.ZOMATO,
            raw_result={
                "item_base_price": "275.00",
                "packaging_charge": "22.00",
                "delivery_fee": "40.00",
                "platform_fee": "10.00",
                "landed_url": "https://www.zomato.com/ncr/order-food-online",
                "confidence": 0.91,
            },
        )
        self.assertEqual(unverified_res["routed_to"], "LIVE")
        self.assertFalse(unverified_res["is_url_verified"])

        # 4. High confidence with verified /order URL + coupon -> LIVE + is_url_verified=True
        verified_res = validate_and_persist_browser_result(
            dish=self.dish,
            zone=zone,
            app_name=AppName.ZOMATO,
            raw_result={
                "item_base_price": "280.00",
                "packaging_charge": "22.00",
                "delivery_fee": "40.00",
                "platform_fee": "10.00",
                "coupon_text": "Flat ₹100 OFF above ₹249 | Use ZOMATO100",
                "landed_url": "https://www.zomato.com/ncr/test-kitchen-cp/order",
                "confidence": 0.95,
            },
        )
        self.assertEqual(verified_res["routed_to"], "LIVE")
        self.assertTrue(verified_res["is_url_verified"])
        self.assertEqual(verified_res["coupon_result"]["routed_to"], "LIVE")

    def test_price_source_adapter_local_snapshot(self):
        from comparator.models import LocationZone
        from comparator.services.price_adapter import PriceSourceAdapter

        zone = LocationZone.objects.create(
            slug="delhi-maujpur-shahdara",
            name="Maujpur, Shahdara",
            city="New Delhi",
            pincode="110053",
            latitude=Decimal("28.691400"),
            longitude=Decimal("77.278800"),
            zomato_city_slug="ncr",
        )
        payload = PriceSourceAdapter.fetch(zone)
        self.assertEqual(payload["zone_slug"], "delhi-maujpur-shahdara")
        self.assertGreaterEqual(len(payload["listings"]), 1)

