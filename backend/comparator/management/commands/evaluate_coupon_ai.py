from decimal import Decimal
from django.core.management.base import BaseCommand

from comparator.pricing import evaluate_best_checkout
from comparator.services.ingestion import parse_promo_text_to_coupon

BENCHMARK_PROMOS = [
    {
        "app": "ZOMATO",
        "text": "50% OFF up to ₹100 | Use TRYNEW above ₹159",
        "expected": {
            "code": "TRYNEW",
            "discount_type": "PERCENT",
            "discount_value": Decimal("50"),
            "max_discount_cap": Decimal("100"),
            "min_order_value": Decimal("159"),
            "scope": "PLATFORM",
            "excluded_categories": [],
        },
        "test_dish": ("McSpicy Chicken Burger", "Burgers"),
        "should_apply": True,
    },
    {
        "app": "SWIGGY",
        "text": "Flat ₹120 OFF on orders above ₹299 | Code SAVE120 | Not valid on beverages & desserts",
        "expected": {
            "code": "SAVE120",
            "discount_type": "FLAT",
            "discount_value": Decimal("120"),
            "max_discount_cap": None,
            "min_order_value": Decimal("299"),
            "scope": "PLATFORM",
            "excluded_categories": ["Cafe & Beverages", "Desserts"],
        },
        "test_dish": ("Caffe Latte (Grande)", "Cafe & Beverages"),
        "should_apply": False,
    },
    {
        "app": "ZOMATO",
        "text": "Gold Exclusive: Valid only on Chicken Whopper | Flat ₹75 OFF above ₹199 | Use WHOPPER75 via UPI",
        "expected": {
            "code": "WHOPPER75",
            "discount_type": "FLAT",
            "discount_value": Decimal("75"),
            "max_discount_cap": None,
            "min_order_value": Decimal("199"),
            "scope": "DISH",
            "target_name": "Chicken Whopper",
            "requires_membership": True,
            "payment_tag": "UPI",
        },
        "test_dish": ("Chicken Whopper", "Burgers"),
        "should_apply": True,
    },
    {
        "app": "SWIGGY",
        "text": "Swiggy One: Flat ₹135 OFF on Pizza above ₹399 | Use ONEPIZZA",
        "expected": {
            "code": "ONEPIZZA",
            "discount_type": "FLAT",
            "discount_value": Decimal("135"),
            "min_order_value": Decimal("399"),
            "scope": "CATEGORY",
            "target_name": "Pizza",
            "requires_membership": True,
        },
        "test_dish": ("Farmhouse Pizza (Medium)", "Pizza"),
        "should_apply": True,
    },
    {
        "app": "EATSURE",
        "text": "Free Delivery on orders above ₹149 | Use FREEDEL",
        "expected": {
            "code": "FREEDEL",
            "discount_type": "FREE_DELIVERY",
            "min_order_value": Decimal("149"),
            "scope": "PLATFORM",
        },
        "test_dish": ("Paneer Tikka Sub (6 Inch)", "Sandwiches & Wraps"),
        "should_apply": True,
    },
    {
        "app": "MAGICPIN",
        "text": "Special weekend treat from partner kitchen",
        "expected": {
            "low_confidence": True,
        },
        "test_dish": ("McSpicy Chicken Burger", "Burgers"),
        "should_apply": False,
    },
]


class Command(BaseCommand):
    help = "Evaluate and calibrate the 3-Stage Coupon AI Pipeline against labeled Indian promo benchmarks."

    def handle(self, *args, **options):
        passed = 0
        total = len(BENCHMARK_PROMOS)

        for idx, case in enumerate(BENCHMARK_PROMOS, start=1):
            detected = parse_promo_text_to_coupon(case["text"], case["app"])
            exp = case["expected"]

            ok = True
            if exp.get("low_confidence"):
                ok = detected.confidence < 0.75
            else:
                for field, val in exp.items():
                    if getattr(detected, field) != val:
                        ok = False
                        self.stdout.write(
                            self.style.WARNING(
                                f"  [Case {idx}] Mismatch {field}: got {getattr(detected, field)!r}, expected {val!r}"
                            )
                        )

            # Stage 2 + Stage 3 simulation
            dish_name, category = case["test_dish"]
            bill = evaluate_best_checkout(
                item_total=Decimal("450.00"),
                packaging=Decimal("20.00"),
                delivery_fee=Decimal("40.00"),
                platform_fee=Decimal("8.00"),
                coupons=[detected] if detected.confidence >= 0.75 else [],
                has_membership=exp.get("requires_membership", False),
                payment_tag=exp.get("payment_tag", ""),
                dish_name=dish_name,
                category=category,
            )
            applied = bill["applied_coupon"] is not None
            if applied != case["should_apply"]:
                ok = False
                self.stdout.write(
                    self.style.WARNING(
                        f"  [Case {idx}] Stage 2/3 apply mismatch for {dish_name}: got {applied}, expected {case['should_apply']}"
                    )
                )

            if ok:
                passed += 1
                self.stdout.write(
                    self.style.SUCCESS(
                        f"[PASS] Case {idx}: {detected.code} ({detected.scope}, conf={detected.confidence:.2f})"
                    )
                )
            else:
                self.stdout.write(self.style.ERROR(f"[FAIL] Case {idx}: {case['text']}"))

        self.stdout.write(
            self.style.SUCCESS(f"\nBenchmark Accuracy: {passed}/{total} ({round(passed * 100 / total)}%)")
        )
