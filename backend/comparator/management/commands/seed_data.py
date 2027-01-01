from datetime import timedelta
from decimal import Decimal
from urllib.parse import quote_plus
from django.core.management.base import BaseCommand
from django.utils import timezone

from comparator.models import (
    AppListing,
    AppName,
    Coupon,
    CouponScope,
    DiscountType,
    Dish,
    LocationZone,
    Restaurant,
)


class Command(BaseCommand):
    help = "Seed popular chain restaurants, cafes, and QSR outlets across Delhi NCR / Noida."

    def handle(self, *args, **options):
        now = timezone.now()

        # Clear existing seed data idempotently
        AppListing.objects.all().delete()
        Coupon.objects.all().delete()
        Dish.objects.all().delete()
        Restaurant.objects.all().delete()
        LocationZone.objects.all().delete()

        zones_spec = [
            # Delhi
            ("delhi-maujpur-shahdara", "Maujpur, Shahdara", "New Delhi", "110053", "28.691400", "77.278800", "ncr"),
            ("delhi-dilshad-garden", "Dilshad Garden", "New Delhi", "110095", "28.675800", "77.321400", "ncr"),
            ("delhi-civil-lines", "Civil Lines", "Delhi", "110054", "28.676900", "77.225000", "ncr"),
            ("delhi-kamla-nagar", "Kamla Nagar", "Delhi", "110007", "28.681400", "77.204400", "ncr"),
            ("delhi-cp", "Connaught Place", "Delhi", "110001", "28.631500", "77.216700", "ncr"),
            ("delhi-saket", "Saket", "Delhi", "110017", "28.524500", "77.206600", "ncr"),
            ("delhi-hauz-khas", "Hauz Khas", "Delhi", "110016", "28.553500", "77.194200", "ncr"),
            ("delhi-rajouri-garden", "Rajouri Garden", "Delhi", "110027", "28.641600", "77.121900", "ncr"),
            ("delhi-karol-bagh", "Karol Bagh", "Delhi", "110005", "28.651900", "77.190900", "ncr"),
            ("delhi-lajpat-nagar", "Lajpat Nagar", "Delhi", "110024", "28.567700", "77.243300", "ncr"),
            ("delhi-dwarka", "Dwarka Sector 12", "Delhi", "110075", "28.592100", "77.046000", "ncr"),
            ("delhi-rohini", "Rohini Sector 7", "Delhi", "110085", "28.716400", "77.115700", "ncr"),
            ("delhi-pitampura", "Pitampura", "Delhi", "110034", "28.698900", "77.131000", "ncr"),
            ("delhi-janakpuri", "Janakpuri", "Delhi", "110058", "28.621900", "77.087800", "ncr"),
            ("delhi-vasant-kunj", "Vasant Kunj", "Delhi", "110070", "28.529300", "77.153900", "ncr"),
            ("delhi-gk", "Greater Kailash", "Delhi", "110048", "28.548200", "77.234500", "ncr"),
            ("delhi-mayur-vihar", "Mayur Vihar Phase 1", "Delhi", "110091", "28.609100", "77.294500", "ncr"),
            ("delhi-preet-vihar", "Preet Vihar", "Delhi", "110092", "28.641500", "77.295000", "ncr"),
            # Noida & Greater Noida
            ("noida-sec-18", "Noida Sector 18", "Noida", "201301", "28.570800", "77.326100", "noida"),
            ("noida-sec-62", "Noida Sector 62", "Noida", "201309", "28.627900", "77.364900", "noida"),
            ("noida-sec-137", "Noida Sector 137", "Noida", "201305", "28.504200", "77.410600", "noida"),
            ("noida-ext", "Noida Extension (Gaur City)", "Noida", "201306", "28.607300", "77.434200", "noida"),
            ("greater-noida-alpha", "Greater Noida Alpha 1", "Greater Noida", "201310", "28.474400", "77.504000", "noida"),
            # Gurugram, Ghaziabad & Faridabad
            ("gurugram-cyber-hub", "Cyber Hub", "Gurugram", "122002", "28.495000", "77.089500", "ncr"),
            ("gurugram-mg-road", "MG Road Gurugram", "Gurugram", "122001", "28.479600", "77.080200", "ncr"),
            ("gurugram-sohna-road", "Sohna Road Gurugram", "Gurugram", "122018", "28.414800", "77.041900", "ncr"),
            ("ghaziabad-indirapuram", "Indirapuram", "Ghaziabad", "201014", "28.641500", "77.371400", "ncr"),
            ("ghaziabad-vaishali", "Vaishali", "Ghaziabad", "201010", "28.644800", "77.339600", "ncr"),
            ("faridabad-sec-15", "Faridabad Sector 15", "Faridabad", "121007", "28.397400", "77.324800", "ncr"),
            # Major Indian Metro Cities
            ("mumbai-bandra", "Bandra West", "Mumbai", "400050", "19.059600", "72.829500", "mumbai"),
            ("bengaluru-indiranagar", "Indiranagar", "Bengaluru", "560038", "12.978400", "77.640800", "bangalore"),
            ("bengaluru-koramangala", "Koramangala", "Bengaluru", "560034", "12.935200", "77.624500", "bangalore"),
            ("hyderabad-banjara-hills", "Banjara Hills", "Hyderabad", "500034", "17.415600", "78.434700", "hyderabad"),
            ("pune-koregaon-park", "Koregaon Park", "Pune", "411001", "18.536200", "73.894000", "pune"),
            ("chennai-tnagar", "T. Nagar", "Chennai", "600017", "13.041800", "80.234100", "chennai"),
            ("kolkata-park-street", "Park Street", "Kolkata", "700016", "22.551300", "88.352000", "kolkata"),
        ]
        zones = {}
        for slug, name, city, pincode, lat, lon, z_slug in zones_spec:
            zones[slug] = LocationZone.objects.create(
                slug=slug,
                name=name,
                city=city,
                pincode=pincode,
                latitude=Decimal(lat),
                longitude=Decimal(lon),
                zomato_city_slug=z_slug,
            )

        restaurants_data = [
            ("McDonald's", "Connaught Place", "Delhi NCR", 28.6315, 77.2167, "delhi-cp"),
            ("Domino's Pizza", "Sector 62 Noida", "Noida", 28.6279, 77.3649, "noida-sec-62"),
            ("Starbucks", "Connaught Place", "Delhi NCR", 28.6315, 77.2167, "delhi-cp"),
            ("KFC", "Saket", "Delhi NCR", 28.5245, 77.2066, "delhi-saket"),
            ("Subway", "Sector 62 Noida", "Noida", 28.6279, 77.3649, "noida-sec-62"),
            ("Burger King", "Saket", "Delhi NCR", 28.5245, 77.2066, "delhi-saket"),
            ("Haldiram's", "Connaught Place", "Delhi NCR", 28.6315, 77.2167, "delhi-cp"),
            ("Biryani Blues", "Sector 18 Noida", "Noida", 28.5708, 77.3261, "noida-sec-18"),
            ("Behrouz Biryani", "Cyber Hub", "Gurugram", 28.4950, 77.0895, "gurugram-cyber-hub"),
            ("Faasos - Wraps & Rolls", "Hauz Khas", "Delhi NCR", 28.5535, 77.1942, "delhi-hauz-khas"),
            ("Pizza Hut", "Rajouri Garden", "Delhi NCR", 28.6416, 77.1219, "delhi-rajouri-garden"),
            ("Taco Bell", "Cyber Hub", "Gurugram", 28.4950, 77.0895, "gurugram-cyber-hub"),
            ("Third Wave Coffee", "Hauz Khas", "Delhi NCR", 28.5535, 77.1942, "delhi-hauz-khas"),
            ("Baskin Robbins", "Lajpat Nagar", "Delhi NCR", 28.5677, 77.2433, "delhi-lajpat-nagar"),
        ]

        restaurants = {}
        for name, locality, city, lat, lon, z_slug in restaurants_data:
            restaurants[name] = Restaurant.objects.create(
                zone=zones[z_slug],
                name=name,
                locality=locality,
                city=city,
                latitude=lat,
                longitude=lon,
            )

        # (restaurant_name, dish_name, category, is_veg, base_prices_by_app)
        # base_prices_by_app: {app: (item_base, packaging, delivery, platform_fee, is_estimated, mins_ago)}
        dish_images = {
            "McSpicy Chicken Burger": "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?auto=format&fit=crop&w=400&q=80",
            "McAloo Tikki Burger Meal": "https://images.unsplash.com/photo-1550547660-d9450f859349?auto=format&fit=crop&w=400&q=80",
            "Peri Peri Fries (Large)": "https://images.unsplash.com/photo-1573080496219-bb080dd4f877?auto=format&fit=crop&w=400&q=80",
            "Farmhouse Pizza (Medium)": "https://images.unsplash.com/photo-1574071318508-1cdbab80d002?auto=format&fit=crop&w=400&q=80",
            "Peppy Paneer Pizza (Medium)": "https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?auto=format&fit=crop&w=400&q=80",
            "Garlic Breadsticks & Dip": "https://images.unsplash.com/photo-1619535860434-ba1d8fa12536?auto=format&fit=crop&w=400&q=80",
            "Java Chip Frappuccino (Grande)": "https://images.unsplash.com/photo-1461023058943-07fcbe16d735?auto=format&fit=crop&w=400&q=80",
            "Caffe Latte (Grande)": "https://images.unsplash.com/photo-1541167760496-1628856ab772?auto=format&fit=crop&w=400&q=80",
            "New York Cheesecake": "https://images.unsplash.com/photo-1524351199678-941a58a3df50?auto=format&fit=crop&w=400&q=80",
            "Zinger Pro Burger": "https://images.unsplash.com/photo-1606755962773-d324e0a13086?auto=format&fit=crop&w=400&q=80",
            "Hot & Crispy Chicken (4 Pcs)": "https://images.unsplash.com/photo-1626645738196-c2a7c87a8f58?auto=format&fit=crop&w=400&q=80",
            "Veg Zinger Box Meal": "https://images.unsplash.com/photo-1594212699903-ec8a3eca50f5?auto=format&fit=crop&w=400&q=80",
            "Paneer Tikka Sub (6 Inch)": "https://images.unsplash.com/photo-1509722747041-616f39b57569?auto=format&fit=crop&w=400&q=80",
            "Roasted Chicken Strips Sub (6 Inch)": "https://images.unsplash.com/photo-1554433607-66b5efe9d304?auto=format&fit=crop&w=400&q=80",
            "Double Dark Chocolate Cookie (2 Pcs)": "https://images.unsplash.com/photo-1499636136210-6f4ee915583e?auto=format&fit=crop&w=400&q=80",
            "Crispy Veg Double Patty Burger": "https://images.unsplash.com/photo-1586190848861-99aa4a171e90?auto=format&fit=crop&w=400&q=80",
            "Chicken Whopper": "https://images.unsplash.com/photo-1553979459-d2229ba7433b?auto=format&fit=crop&w=400&q=80",
            "Chocolate Thick Shake": "https://images.unsplash.com/photo-1572490122747-3968b75cc699?auto=format&fit=crop&w=400&q=80",
            "Chole Bhature": "https://commons.wikimedia.org/wiki/Special:FilePath/Chole_Bhature-01.jpg?width=400",
            "Raj Kachori": "https://images.unsplash.com/photo-1601050690597-df0568f70950?auto=format&fit=crop&w=400&q=80",
            "Kesar Rasmalai (2 Pcs)": "https://commons.wikimedia.org/wiki/Special:FilePath/Kesaria_Rasmalai_-_Haldirams_-_Kolkata_2016-10-08_9738.JPG?width=400",
            "Hyderabadi Chicken Dum Biryani": "https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?auto=format&fit=crop&w=400&q=80",
            "Subz Paneer Dum Biryani": "https://commons.wikimedia.org/wiki/Special:FilePath/Paneer_Biriyani_02.jpg?width=400",
            "Double Ka Meetha": "https://commons.wikimedia.org/wiki/Special:FilePath/Double_ka_Meetha.jpg?width=400",
            "Dal Makhani": "https://images.unsplash.com/photo-1546833999-b9f581a1996d?auto=format&fit=crop&w=400&q=80",
            "Butter Chicken": "https://images.unsplash.com/photo-1603894584373-5ac82b2ae398?auto=format&fit=crop&w=400&q=80",
            "Garlic Naan (2 Pcs)": "https://images.unsplash.com/photo-1601050690117-94f5f6fa8bd7?auto=format&fit=crop&w=400&q=80",
            "Butter Chicken Biryani": "https://images.unsplash.com/photo-1589302168068-964664d93dc0?auto=format&fit=crop&w=400&q=80",
            "Paneer Makhani Bowl": "https://images.unsplash.com/photo-1631452180519-c014fe946bc7?auto=format&fit=crop&w=400&q=80",
            "Classic Cold Coffee": "https://images.unsplash.com/photo-1517701550927-30cf4ba1dba5?auto=format&fit=crop&w=400&q=80",
            "Royal Chicken Dum Biryani": "https://images.unsplash.com/photo-1633945274405-b6c8069047b0?auto=format&fit=crop&w=400&q=80",
            "Lazeez Bhuna Murgh Biryani": "https://images.unsplash.com/photo-1599043513900-ed6fe01d3833?auto=format&fit=crop&w=400&q=80",
            "Gulab Jamun (2 Pcs)": "https://commons.wikimedia.org/wiki/Special:FilePath/Gulab_Jamun.jpg?width=400",
            "Masala Paneer Tikka Wrap": "https://images.unsplash.com/photo-1626700051175-6818013e1d4f?auto=format&fit=crop&w=400&q=80",
            "Double Egg Chicken Roll": "https://images.unsplash.com/photo-1626700051175-6818013e1d4f?auto=format&fit=crop&w=400&q=80",
            "Mint Chaas": "https://commons.wikimedia.org/wiki/Special:FilePath/Masala_Buttermilk.JPG?width=400",
            "Margherita Pan Pizza (Medium)": "https://images.unsplash.com/photo-1513104890138-7c749659a591?auto=format&fit=crop&w=400&q=80",
            "Crunchy Taco Supreme": "https://images.unsplash.com/photo-1551504734-5ee1c4a1479b?auto=format&fit=crop&w=400&q=80",
            "Vietnamese Cold Brew": "https://images.unsplash.com/photo-1517701550927-30cf4ba1dba5?auto=format&fit=crop&w=400&q=80",
            "Mississippi Mud Ice Cream (Tub)": "https://images.unsplash.com/photo-1563805042-7684c019e1cb?auto=format&fit=crop&w=400&q=80",
        }

        dishes_spec = [
            (
                "McDonald's",
                "McSpicy Chicken Burger",
                "Burgers",
                False,
                {
                    AppName.ZOMATO: ("215.00", "18.00", "39.00", "8.00", False, 6),
                    AppName.SWIGGY: ("209.00", "15.00", "35.00", "7.00", False, 9),
                    AppName.MAGICPIN: ("189.00", "12.00", "25.00", "3.00", False, 16),
                    AppName.EATSURE: ("199.00", "0.00", "29.00", "0.00", True, 42),
                },
            ),
            (
                "McDonald's",
                "McAloo Tikki Burger Meal",
                "Burgers",
                True,
                {
                    AppName.ZOMATO: ("199.00", "18.00", "39.00", "8.00", False, 8),
                    AppName.SWIGGY: ("195.00", "15.00", "35.00", "7.00", False, 11),
                    AppName.MAGICPIN: ("175.00", "12.00", "25.00", "3.00", False, 19),
                },
            ),
            (
                "McDonald's",
                "Peri Peri Fries (Large)",
                "Snacks",
                True,
                {
                    AppName.ZOMATO: ("149.00", "12.00", "39.00", "8.00", False, 12),
                    AppName.SWIGGY: ("145.00", "10.00", "35.00", "7.00", False, 10),
                    AppName.MAGICPIN: ("129.00", "8.00", "25.00", "3.00", True, 35),
                },
            ),
            (
                "Domino's Pizza",
                "Farmhouse Pizza (Medium)",
                "Pizza",
                True,
                {
                    AppName.ZOMATO: ("459.00", "25.00", "45.00", "10.00", False, 5),
                    AppName.SWIGGY: ("449.00", "22.00", "40.00", "8.00", False, 7),
                    AppName.MAGICPIN: ("399.00", "18.00", "29.00", "4.00", False, 15),
                    AppName.EATSURE: ("429.00", "0.00", "29.00", "0.00", True, 38),
                },
            ),
            (
                "Domino's Pizza",
                "Peppy Paneer Pizza (Medium)",
                "Pizza",
                True,
                {
                    AppName.ZOMATO: ("459.00", "25.00", "45.00", "10.00", False, 6),
                    AppName.SWIGGY: ("449.00", "22.00", "40.00", "8.00", False, 8),
                    AppName.MAGICPIN: ("405.00", "18.00", "29.00", "4.00", False, 20),
                },
            ),
            (
                "Domino's Pizza",
                "Garlic Breadsticks & Dip",
                "Snacks",
                True,
                {
                    AppName.ZOMATO: ("139.00", "15.00", "45.00", "10.00", False, 14),
                    AppName.SWIGGY: ("135.00", "12.00", "40.00", "8.00", False, 11),
                    AppName.MAGICPIN: ("119.00", "10.00", "29.00", "4.00", False, 22),
                },
            ),
            (
                "Starbucks",
                "Java Chip Frappuccino (Grande)",
                "Cafe & Beverages",
                True,
                {
                    AppName.ZOMATO: ("415.00", "25.00", "49.00", "10.00", False, 4),
                    AppName.SWIGGY: ("405.00", "22.00", "44.00", "8.00", False, 7),
                    AppName.MAGICPIN: ("375.00", "15.00", "32.00", "4.00", True, 30),
                },
            ),
            (
                "Starbucks",
                "Caffe Latte (Grande)",
                "Cafe & Beverages",
                True,
                {
                    AppName.ZOMATO: ("345.00", "20.00", "49.00", "10.00", False, 6),
                    AppName.SWIGGY: ("339.00", "18.00", "44.00", "8.00", False, 9),
                    AppName.MAGICPIN: ("315.00", "15.00", "32.00", "4.00", False, 18),
                },
            ),
            (
                "Starbucks",
                "New York Cheesecake",
                "Desserts",
                True,
                {
                    AppName.ZOMATO: ("365.00", "20.00", "49.00", "10.00", False, 10),
                    AppName.SWIGGY: ("355.00", "18.00", "44.00", "8.00", False, 12),
                    AppName.MAGICPIN: ("329.00", "15.00", "32.00", "4.00", True, 45),
                },
            ),
            (
                "KFC",
                "Zinger Pro Burger",
                "Burgers",
                False,
                {
                    AppName.ZOMATO: ("249.00", "20.00", "42.00", "9.00", False, 5),
                    AppName.SWIGGY: ("245.00", "18.00", "38.00", "7.00", False, 8),
                    AppName.MAGICPIN: ("219.00", "12.00", "28.00", "3.00", False, 17),
                    AppName.EATSURE: ("235.00", "0.00", "29.00", "0.00", True, 40),
                },
            ),
            (
                "KFC",
                "Hot & Crispy Chicken (4 Pcs)",
                "Chicken & Buckets",
                False,
                {
                    AppName.ZOMATO: ("439.00", "28.00", "42.00", "9.00", False, 7),
                    AppName.SWIGGY: ("429.00", "25.00", "38.00", "7.00", False, 9),
                    AppName.MAGICPIN: ("389.00", "18.00", "28.00", "3.00", False, 21),
                },
            ),
            (
                "KFC",
                "Veg Zinger Box Meal",
                "Meals",
                True,
                {
                    AppName.ZOMATO: ("319.00", "22.00", "42.00", "9.00", False, 11),
                    AppName.SWIGGY: ("309.00", "20.00", "38.00", "7.00", False, 13),
                    AppName.MAGICPIN: ("279.00", "15.00", "28.00", "3.00", False, 25),
                },
            ),
            (
                "Subway",
                "Paneer Tikka Sub (6 Inch)",
                "Sandwiches & Wraps",
                True,
                {
                    AppName.ZOMATO: ("259.00", "18.00", "40.00", "8.00", False, 6),
                    AppName.SWIGGY: ("255.00", "15.00", "35.00", "7.00", False, 8),
                    AppName.MAGICPIN: ("229.00", "12.00", "25.00", "3.00", False, 15),
                    AppName.EATSURE: ("239.00", "0.00", "25.00", "0.00", False, 4),
                },
            ),
            (
                "Subway",
                "Roasted Chicken Strips Sub (6 Inch)",
                "Sandwiches & Wraps",
                False,
                {
                    AppName.ZOMATO: ("279.00", "18.00", "40.00", "8.00", False, 7),
                    AppName.SWIGGY: ("275.00", "15.00", "35.00", "7.00", False, 10),
                    AppName.MAGICPIN: ("245.00", "12.00", "25.00", "3.00", False, 19),
                    AppName.EATSURE: ("259.00", "0.00", "25.00", "0.00", False, 5),
                },
            ),
            (
                "Subway",
                "Double Dark Chocolate Cookie (2 Pcs)",
                "Desserts",
                True,
                {
                    AppName.ZOMATO: ("119.00", "10.00", "40.00", "8.00", False, 12),
                    AppName.SWIGGY: ("115.00", "10.00", "35.00", "7.00", False, 14),
                    AppName.EATSURE: ("105.00", "0.00", "25.00", "0.00", False, 6),
                },
            ),
            (
                "Burger King",
                "Crispy Veg Double Patty Burger",
                "Burgers",
                True,
                {
                    AppName.ZOMATO: ("159.00", "15.00", "39.00", "8.00", False, 5),
                    AppName.SWIGGY: ("155.00", "14.00", "35.00", "7.00", False, 7),
                    AppName.MAGICPIN: ("139.00", "10.00", "25.00", "3.00", False, 14),
                    AppName.EATSURE: ("149.00", "0.00", "25.00", "0.00", False, 3),
                },
            ),
            (
                "Burger King",
                "Chicken Whopper",
                "Burgers",
                False,
                {
                    AppName.ZOMATO: ("239.00", "18.00", "39.00", "8.00", False, 6),
                    AppName.SWIGGY: ("235.00", "15.00", "35.00", "7.00", False, 9),
                    AppName.MAGICPIN: ("209.00", "12.00", "25.00", "3.00", False, 18),
                    AppName.EATSURE: ("219.00", "0.00", "25.00", "0.00", False, 4),
                },
            ),
            (
                "Burger King",
                "Chocolate Thick Shake",
                "Cafe & Beverages",
                True,
                {
                    AppName.ZOMATO: ("199.00", "15.00", "39.00", "8.00", False, 10),
                    AppName.SWIGGY: ("189.00", "12.00", "35.00", "7.00", False, 11),
                    AppName.MAGICPIN: ("169.00", "10.00", "25.00", "3.00", False, 20),
                },
            ),
            (
                "Haldiram's",
                "Chole Bhature",
                "Main Course",
                True,
                {
                    AppName.ZOMATO: ("185.00", "20.00", "39.00", "8.00", False, 12),
                    AppName.SWIGGY: ("189.00", "18.00", "35.00", "7.00", False, 8),
                    AppName.MAGICPIN: ("165.00", "15.00", "25.00", "3.00", False, 18),
                    AppName.EATSURE: ("180.00", "0.00", "30.00", "0.00", True, 45),
                },
            ),
            (
                "Haldiram's",
                "Raj Kachori",
                "Snacks",
                True,
                {
                    AppName.ZOMATO: ("149.00", "15.00", "39.00", "8.00", False, 10),
                    AppName.SWIGGY: ("145.00", "15.00", "35.00", "7.00", False, 14),
                    AppName.MAGICPIN: ("135.00", "10.00", "25.00", "3.00", False, 22),
                },
            ),
            (
                "Haldiram's",
                "Kesar Rasmalai (2 Pcs)",
                "Desserts",
                True,
                {
                    AppName.ZOMATO: ("130.00", "15.00", "39.00", "8.00", False, 15),
                    AppName.SWIGGY: ("128.00", "12.00", "35.00", "7.00", False, 9),
                    AppName.MAGICPIN: ("118.00", "10.00", "25.00", "3.00", True, 55),
                },
            ),
            (
                "Biryani Blues",
                "Hyderabadi Chicken Dum Biryani",
                "Biryani",
                False,
                {
                    AppName.ZOMATO: ("349.00", "25.00", "45.00", "10.00", False, 5),
                    AppName.SWIGGY: ("339.00", "22.00", "40.00", "8.00", False, 7),
                    AppName.MAGICPIN: ("299.00", "18.00", "29.00", "4.00", False, 20),
                    AppName.EATSURE: ("329.00", "0.00", "29.00", "0.00", False, 11),
                },
            ),
            (
                "Biryani Blues",
                "Subz Paneer Dum Biryani",
                "Biryani",
                True,
                {
                    AppName.ZOMATO: ("299.00", "25.00", "45.00", "10.00", False, 6),
                    AppName.SWIGGY: ("295.00", "22.00", "40.00", "8.00", False, 9),
                    AppName.MAGICPIN: ("265.00", "18.00", "29.00", "4.00", False, 19),
                    AppName.EATSURE: ("289.00", "0.00", "29.00", "0.00", True, 40),
                },
            ),
            (
                "Biryani Blues",
                "Double Ka Meetha",
                "Desserts",
                True,
                {
                    AppName.ZOMATO: ("129.00", "15.00", "45.00", "10.00", False, 15),
                    AppName.SWIGGY: ("125.00", "12.00", "40.00", "8.00", False, 12),
                    AppName.MAGICPIN: ("110.00", "10.00", "29.00", "4.00", False, 25),
                },
            ),
            (
                "Behrouz Biryani",
                "Royal Chicken Dum Biryani",
                "Biryani",
                False,
                {
                    AppName.ZOMATO: ("389.00", "28.00", "45.00", "10.00", False, 8),
                    AppName.SWIGGY: ("379.00", "25.00", "40.00", "8.00", False, 6),
                    AppName.MAGICPIN: ("349.00", "20.00", "30.00", "4.00", True, 38),
                    AppName.EATSURE: ("349.00", "0.00", "25.00", "0.00", False, 3),
                },
            ),
            (
                "Behrouz Biryani",
                "Lazeez Bhuna Murgh Biryani",
                "Biryani",
                False,
                {
                    AppName.ZOMATO: ("409.00", "28.00", "45.00", "10.00", False, 9),
                    AppName.SWIGGY: ("399.00", "25.00", "40.00", "8.00", False, 7),
                    AppName.EATSURE: ("369.00", "0.00", "25.00", "0.00", False, 4),
                },
            ),
            (
                "Behrouz Biryani",
                "Gulab Jamun (2 Pcs)",
                "Desserts",
                True,
                {
                    AppName.ZOMATO: ("99.00", "10.00", "45.00", "10.00", False, 10),
                    AppName.SWIGGY: ("95.00", "10.00", "40.00", "8.00", False, 11),
                    AppName.EATSURE: ("89.00", "0.00", "25.00", "0.00", False, 5),
                },
            ),
            (
                "Faasos - Wraps & Rolls",
                "Masala Paneer Tikka Wrap",
                "Sandwiches & Wraps",
                True,
                {
                    AppName.ZOMATO: ("219.00", "18.00", "39.00", "8.00", False, 6),
                    AppName.SWIGGY: ("215.00", "15.00", "35.00", "7.00", False, 8),
                    AppName.MAGICPIN: ("189.00", "12.00", "25.00", "3.00", False, 17),
                    AppName.EATSURE: ("199.00", "0.00", "25.00", "0.00", False, 4),
                },
            ),
            (
                "Faasos - Wraps & Rolls",
                "Double Egg Chicken Roll",
                "Sandwiches & Wraps",
                False,
                {
                    AppName.ZOMATO: ("239.00", "18.00", "39.00", "8.00", False, 7),
                    AppName.SWIGGY: ("235.00", "15.00", "35.00", "7.00", False, 9),
                    AppName.MAGICPIN: ("205.00", "12.00", "25.00", "3.00", False, 21),
                    AppName.EATSURE: ("215.00", "0.00", "25.00", "0.00", False, 3),
                },
            ),
            (
                "Faasos - Wraps & Rolls",
                "Mint Chaas",
                "Cafe & Beverages",
                True,
                {
                    AppName.ZOMATO: ("89.00", "10.00", "39.00", "8.00", False, 10),
                    AppName.SWIGGY: ("85.00", "10.00", "35.00", "7.00", False, 12),
                    AppName.EATSURE: ("75.00", "0.00", "25.00", "0.00", False, 5),
                },
            ),
            (
                "Pizza Hut",
                "Margherita Pan Pizza (Medium)",
                "Pizza",
                True,
                {
                    AppName.ZOMATO: ("349.00", "25.00", "42.00", "9.00", False, 7),
                    AppName.SWIGGY: ("339.00", "22.00", "38.00", "8.00", False, 9),
                    AppName.MAGICPIN: ("299.00", "15.00", "28.00", "4.00", False, 16),
                },
            ),
            (
                "Taco Bell",
                "Crunchy Taco Supreme",
                "Snacks",
                True,
                {
                    AppName.ZOMATO: ("169.00", "15.00", "39.00", "8.00", False, 8),
                    AppName.SWIGGY: ("165.00", "14.00", "35.00", "7.00", False, 10),
                    AppName.MAGICPIN: ("149.00", "10.00", "25.00", "3.00", False, 18),
                },
            ),
            (
                "Third Wave Coffee",
                "Vietnamese Cold Brew",
                "Cafe & Beverages",
                True,
                {
                    AppName.ZOMATO: ("265.00", "18.00", "42.00", "9.00", False, 6),
                    AppName.SWIGGY: ("259.00", "15.00", "38.00", "7.00", False, 8),
                    AppName.MAGICPIN: ("235.00", "12.00", "28.00", "4.00", False, 15),
                },
            ),
            (
                "Baskin Robbins",
                "Mississippi Mud Ice Cream (Tub)",
                "Desserts",
                True,
                {
                    AppName.ZOMATO: ("385.00", "25.00", "45.00", "9.00", False, 5),
                    AppName.SWIGGY: ("379.00", "22.00", "40.00", "8.00", False, 7),
                    AppName.MAGICPIN: ("339.00", "18.00", "29.00", "4.00", False, 14),
                },
            ),
        ]

        # Zone-specific fee/price deltas so switching locations visibly changes the winner
        default_zone_deltas = {
            AppName.ZOMATO: (Decimal("0.00"), Decimal("0.00"), Decimal("0.00"), Decimal("0.00")),
            AppName.SWIGGY: (Decimal("0.00"), Decimal("0.00"), Decimal("0.00"), Decimal("0.00")),
            AppName.MAGICPIN: (Decimal("0.00"), Decimal("0.00"), Decimal("0.00"), Decimal("0.00")),
            AppName.EATSURE: (Decimal("0.00"), Decimal("0.00"), Decimal("0.00"), Decimal("0.00")),
        }
        zone_deltas = {
            "noida-sec-62": {
                AppName.ZOMATO: (Decimal("-10.00"), Decimal("-3.00"), Decimal("-7.00"), Decimal("-1.00")),
                AppName.SWIGGY: (Decimal("6.00"), Decimal("3.00"), Decimal("5.00"), Decimal("1.00")),
                AppName.MAGICPIN: (Decimal("6.00"), Decimal("2.00"), Decimal("4.00"), Decimal("0.00")),
                AppName.EATSURE: (Decimal("-5.00"), Decimal("0.00"), Decimal("-4.00"), Decimal("0.00")),
            },
            "noida-sec-18": {
                AppName.ZOMATO: (Decimal("-5.00"), Decimal("-2.00"), Decimal("-4.00"), Decimal("0.00")),
                AppName.SWIGGY: (Decimal("-4.00"), Decimal("0.00"), Decimal("-3.00"), Decimal("0.00")),
                AppName.MAGICPIN: (Decimal("2.00"), Decimal("0.00"), Decimal("2.00"), Decimal("0.00")),
                AppName.EATSURE: (Decimal("-6.00"), Decimal("0.00"), Decimal("-4.00"), Decimal("0.00")),
            },
            "delhi-cp": {
                AppName.ZOMATO: (Decimal("15.00"), Decimal("5.00"), Decimal("8.00"), Decimal("2.00")),
                AppName.SWIGGY: (Decimal("-5.00"), Decimal("0.00"), Decimal("-5.00"), Decimal("0.00")),
                AppName.MAGICPIN: (Decimal("12.00"), Decimal("4.00"), Decimal("6.00"), Decimal("1.00")),
                AppName.EATSURE: (Decimal("10.00"), Decimal("5.00"), Decimal("6.00"), Decimal("0.00")),
            },
            "delhi-saket": {
                AppName.ZOMATO: (Decimal("5.00"), Decimal("2.00"), Decimal("4.00"), Decimal("1.00")),
                AppName.SWIGGY: (Decimal("8.00"), Decimal("2.00"), Decimal("4.00"), Decimal("1.00")),
                AppName.MAGICPIN: (Decimal("-12.00"), Decimal("-2.00"), Decimal("-5.00"), Decimal("0.00")),
                AppName.EATSURE: (Decimal("0.00"), Decimal("0.00"), Decimal("0.00"), Decimal("0.00")),
            },
            "delhi-hauz-khas": {
                AppName.ZOMATO: (Decimal("4.00"), Decimal("2.00"), Decimal("3.00"), Decimal("1.00")),
                AppName.SWIGGY: (Decimal("-3.00"), Decimal("0.00"), Decimal("-2.00"), Decimal("0.00")),
                AppName.MAGICPIN: (Decimal("-6.00"), Decimal("0.00"), Decimal("-3.00"), Decimal("0.00")),
                AppName.EATSURE: (Decimal("-2.00"), Decimal("0.00"), Decimal("0.00"), Decimal("0.00")),
            },
            "gurugram-cyber-hub": {
                AppName.ZOMATO: (Decimal("12.00"), Decimal("4.00"), Decimal("6.00"), Decimal("2.00")),
                AppName.SWIGGY: (Decimal("10.00"), Decimal("4.00"), Decimal("5.00"), Decimal("1.00")),
                AppName.MAGICPIN: (Decimal("-4.00"), Decimal("0.00"), Decimal("0.00"), Decimal("0.00")),
                AppName.EATSURE: (Decimal("5.00"), Decimal("0.00"), Decimal("3.00"), Decimal("0.00")),
            },
        }

        dish_count = 0
        listings_to_create = []
        for r_name, d_name, cat, is_veg, apps in dishes_spec:
            dish = Dish.objects.create(
                restaurant=restaurants[r_name],
                name=d_name,
                category=cat,
                is_veg=is_veg,
                image_url=dish_images.get(d_name, ""),
            )
            dish_count += 1
            query_str = quote_plus(f"{r_name} {d_name}")

            for z_slug, zone_obj in zones.items():
                is_noida = zone_obj.zomato_city_slug == "noida"
                z_map = zone_deltas.get(z_slug, default_zone_deltas)
                for app_name, (base, pkg, deliv, plat, est, mins) in apps.items():
                    d_base, d_pkg, d_deliv, d_plat = z_map[app_name]
                    final_base = max(Decimal("49.00"), Decimal(base) + d_base)
                    final_pkg = max(Decimal("0.00"), Decimal(pkg) + d_pkg)
                    final_deliv = max(Decimal("0.00"), Decimal(deliv) + d_deliv)
                    final_plat = max(Decimal("0.00"), Decimal(plat) + d_plat)

                    outlet_url = ""
                    portal_url = ""
                    is_verified = False

                    if app_name == AppName.ZOMATO:
                        portal_url = f"https://www.zomato.com/{zone_obj.zomato_city_slug}/order-food-online"
                        real_url = portal_url
                        if z_slug == "delhi-cp" and r_name == "McDonald's" and d_name == "McSpicy Chicken Burger":
                            outlet_url = "https://www.zomato.com/ncr/mcdonalds-connaught-place-new-delhi/order"
                            is_verified = True
                        elif r_name == "Starbucks" and d_name == "Caffe Latte (Grande)":
                            # Intentionally unverified slug to test guard
                            outlet_url = "https://www.zomato.com/ncr/starbucks-unverified-slug/order"
                            is_verified = False
                    elif app_name == AppName.SWIGGY:
                        real_url = f"https://www.swiggy.com/search?query={query_str}"
                        is_verified = True
                    elif app_name == AppName.MAGICPIN:
                        city_slug = zone_obj.city.replace(" ", "-")
                        portal_url = f"https://magicpin.in/{city_slug}/food-delivery/"
                        real_url = portal_url
                    else:
                        portal_url = "https://www.eatsure.com/"
                        real_url = portal_url

                    listings_to_create.append(
                        AppListing(
                            dish=dish,
                            zone=zone_obj,
                            app_name=app_name,
                            deep_link=real_url,
                            outlet_order_url=outlet_url,
                            city_portal_url=portal_url,
                            is_url_verified=is_verified,
                            item_base_price=final_base,
                            packaging_charge=final_pkg,
                            base_delivery_fee=final_deliv,
                            delivery_fee=final_deliv,
                            platform_fee=final_plat,
                            in_stock=True,
                            confidence_score=0.72 if est else 0.98,
                            is_estimated=est,
                            last_synced=now - timedelta(minutes=mins),
                        )
                    )

        AppListing.objects.bulk_create(listings_to_create, batch_size=500)
        listing_count = len(listings_to_create)

        coupons_spec = [
            # Zomato
            dict(
                app_name=AppName.ZOMATO,
                code="TRYNEW",
                description="50% OFF up to ₹100 on orders above ₹159",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.PERCENT,
                discount_value=Decimal("50"),
                max_discount_cap=Decimal("100"),
                min_order_value=Decimal("159"),
            ),
            dict(
                app_name=AppName.ZOMATO,
                code="ZOMATOPARTY",
                description="Flat ₹120 OFF on orders above ₹349",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("120"),
                min_order_value=Decimal("349"),
            ),
            dict(
                app_name=AppName.ZOMATO,
                code="HDFC125",
                description="Flat ₹125 OFF on HDFC Cards above ₹399",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("125"),
                min_order_value=Decimal("399"),
                payment_tag="HDFC",
            ),
            dict(
                app_name=AppName.ZOMATO,
                code="GOLDVIP",
                description="Extra ₹75 OFF for Zomato Gold above ₹249",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("75"),
                min_order_value=Decimal("249"),
                requires_membership=True,
            ),
            # Swiggy
            dict(
                app_name=AppName.SWIGGY,
                code="WELCOME50",
                description="50% OFF up to ₹90 on orders above ₹149",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.PERCENT,
                discount_value=Decimal("50"),
                max_discount_cap=Decimal("90"),
                min_order_value=Decimal("149"),
            ),
            dict(
                app_name=AppName.SWIGGY,
                code="SWIGGYIT",
                description="Flat ₹120 OFF on orders above ₹249",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("120"),
                min_order_value=Decimal("249"),
            ),
            dict(
                app_name=AppName.SWIGGY,
                code="UPI50",
                description="Flat ₹50 OFF via UPI above ₹199",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("50"),
                min_order_value=Decimal("199"),
                payment_tag="UPI",
            ),
            dict(
                app_name=AppName.SWIGGY,
                code="ONEPIZZA",
                description="Flat ₹135 OFF on Pizza for Swiggy One above ₹399",
                scope=CouponScope.CATEGORY,
                target_name="Pizza",
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("135"),
                min_order_value=Decimal("399"),
                requires_membership=True,
            ),
            dict(
                app_name=AppName.SWIGGY,
                code="ONEBIRYANI",
                description="Flat ₹110 OFF on Biryani for Swiggy One above ₹279",
                scope=CouponScope.CATEGORY,
                target_name="Biryani",
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("110"),
                min_order_value=Decimal("279"),
                requires_membership=True,
            ),
            # Magicpin
            dict(
                app_name=AppName.MAGICPIN,
                code="ONDC60",
                description="Flat ₹60 OFF on ONDC orders above ₹179",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("60"),
                min_order_value=Decimal("179"),
            ),
            dict(
                app_name=AppName.MAGICPIN,
                code="MAGIC100",
                description="40% OFF up to ₹100 on orders above ₹249",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.PERCENT,
                discount_value=Decimal("40"),
                max_discount_cap=Decimal("100"),
                min_order_value=Decimal("249"),
            ),
            dict(
                app_name=AppName.MAGICPIN,
                code="MAGICUPI",
                description="Flat ₹45 OFF via UPI above ₹149",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("45"),
                min_order_value=Decimal("149"),
                payment_tag="UPI",
            ),
            # EatSure
            dict(
                app_name=AppName.EATSURE,
                code="SURE100",
                description="Flat ₹100 OFF on orders above ₹299",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("100"),
                min_order_value=Decimal("299"),
            ),
            dict(
                app_name=AppName.EATSURE,
                code="EATSURE40",
                description="40% OFF up to ₹120 on orders above ₹249",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.PERCENT,
                discount_value=Decimal("40"),
                max_discount_cap=Decimal("120"),
                min_order_value=Decimal("249"),
            ),
            dict(
                app_name=AppName.EATSURE,
                code="FREEDEL",
                description="Free Delivery on EatSure orders above ₹149",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.FREE_DELIVERY,
                discount_value=Decimal("0"),
                min_order_value=Decimal("149"),
            ),
            # Zone-specific coupons
            dict(
                app_name=AppName.ZOMATO,
                zone=zones["noida-sec-62"],
                code="NOIDA85",
                description="Flat ₹85 OFF in Noida Sector 62 above ₹199",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("85"),
                min_order_value=Decimal("199"),
            ),
            dict(
                app_name=AppName.SWIGGY,
                zone=zones["delhi-cp"],
                code="CPFLAT110",
                description="Flat ₹110 OFF in Connaught Place above ₹199",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.FLAT,
                discount_value=Decimal("110"),
                min_order_value=Decimal("199"),
            ),
            dict(
                app_name=AppName.MAGICPIN,
                zone=zones["delhi-saket"],
                code="SAKET50",
                description="50% OFF up to ₹125 in Saket above ₹179",
                scope=CouponScope.PLATFORM,
                discount_type=DiscountType.PERCENT,
                discount_value=Decimal("50"),
                max_discount_cap=Decimal("125"),
                min_order_value=Decimal("179"),
            ),
        ]

        for c in coupons_spec:
            Coupon.objects.create(
                expires_at=now + timedelta(days=30),
                is_active=True,
                **c,
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(restaurants)} chain outlets, {dish_count} items, "
                f"{listing_count} listings, and {len(coupons_spec)} coupons."
            )
        )
