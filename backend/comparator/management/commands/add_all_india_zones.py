from decimal import Decimal

from django.core.management.base import BaseCommand

from comparator.models import LocationZone

# Major delivery zones covering ALL 28 Indian States and 8 Union Territories
ALL_INDIA_ZONES = [
    # Andhra Pradesh
    ("ap-visakhapatnam", "MVP Colony, Visakhapatnam", "Visakhapatnam, Andhra Pradesh", "530017", "17.741800", "83.337000", "visakhapatnam"),
    ("ap-vijayawada", "MG Road, Vijayawada", "Vijayawada, Andhra Pradesh", "520010", "16.506200", "80.648000", "vijayawada"),
    # Arunachal Pradesh
    ("ar-itanagar", "Naharlagun / Itanagar", "Itanagar, Arunachal Pradesh", "791111", "27.084400", "93.605300", "itanagar"),
    # Assam
    ("as-guwahati", "GS Road, Guwahati", "Guwahati, Assam", "781005", "26.144500", "91.736200", "guwahati"),
    # Bihar
    ("br-patna", "Boring Road, Patna", "Patna, Bihar", "800001", "25.615500", "85.114400", "patna"),
    # Chhattisgarh
    ("cg-raipur", "Civil Lines, Raipur", "Raipur, Chhattisgarh", "492001", "21.251400", "81.629600", "raipur"),
    # Goa
    ("ga-panaji", "Panaji, Goa", "Panaji, Goa", "403001", "15.490900", "73.827800", "goa"),
    # Gujarat
    ("gj-ahmedabad", "SG Highway, Ahmedabad", "Ahmedabad, Gujarat", "380054", "23.022500", "72.571400", "ahmedabad"),
    ("gj-surat", "Vesu, Surat", "Surat, Gujarat", "395007", "21.141800", "72.770900", "surat"),
    ("gj-vadodara", "Alkapuri, Vadodara", "Vadodara, Gujarat", "390007", "22.307200", "73.181200", "vadodara"),
    # Haryana (in addition to Gurugram & Faridabad already seeded)
    ("hr-panipat", "Model Town, Panipat", "Panipat, Haryana", "132103", "29.390900", "76.963500", "panipat"),
    # Himachal Pradesh
    ("hp-shimla", "Mall Road, Shimla", "Shimla, Himachal Pradesh", "171001", "31.104800", "77.173400", "shimla"),
    # Jharkhand
    ("jh-ranchi", "Lalpur, Ranchi", "Ranchi, Jharkhand", "834001", "23.344100", "85.309600", "ranchi"),
    # Karnataka (in addition to Bengaluru already seeded)
    ("ka-mysuru", "VV Mohalla, Mysuru", "Mysuru, Karnataka", "570002", "12.295800", "76.639400", "mysore"),
    # Kerala
    ("kl-kochi", "MG Road, Kochi", "Kochi, Kerala", "682016", "9.931200", "76.267300", "kochi"),
    ("kl-thiruvananthapuram", "Kowdiar, Thiruvananthapuram", "Thiruvananthapuram, Kerala", "695003", "8.524100", "76.936600", "trivandrum"),
    # Madhya Pradesh
    ("mp-indore", "Vijay Nagar, Indore", "Indore, Madhya Pradesh", "452010", "22.753300", "75.893700", "indore"),
    ("mp-bhopal", "MP Nagar, Bhopal", "Bhopal, Madhya Pradesh", "462011", "23.231300", "77.432600", "bhopal"),
    # Maharashtra (in addition to Mumbai & Pune already seeded)
    ("mh-nagpur", "Dharampeth, Nagpur", "Nagpur, Maharashtra", "440010", "21.145800", "79.088200", "nagpur"),
    # Manipur
    ("mn-imphal", "Thangal Bazar, Imphal", "Imphal, Manipur", "795001", "24.817000", "93.936800", "imphal"),
    # Meghalaya
    ("ml-shillong", "Police Bazar, Shillong", "Shillong, Meghalaya", "793001", "25.578800", "91.893300", "shillong"),
    # Mizoram
    ("mz-aizawl", "Zarkawt, Aizawl", "Aizawl, Mizoram", "796007", "23.727100", "92.717600", "aizawl"),
    # Nagaland
    ("nl-kohima", "Main Town, Kohima", "Kohima, Nagaland", "797001", "25.675100", "94.108600", "kohima"),
    # Odisha
    ("od-bhubaneswar", "Patia, Bhubaneswar", "Bhubaneswar, Odisha", "751024", "20.296100", "85.824500", "bhubaneswar"),
    # Punjab
    ("pb-amritsar", "Ranjit Avenue, Amritsar", "Amritsar, Punjab", "143001", "31.634000", "74.872300", "amritsar"),
    ("pb-ludhiana", "Sarabha Nagar, Ludhiana", "Ludhiana, Punjab", "141001", "30.901000", "75.857300", "ludhiana"),
    # Rajasthan
    ("rj-jaipur", "C Scheme, Jaipur", "Jaipur, Rajasthan", "302001", "26.912400", "75.787300", "jaipur"),
    ("rj-udaipur", "Fatehpura, Udaipur", "Udaipur, Rajasthan", "313001", "24.585400", "73.712500", "udaipur"),
    # Sikkim
    ("sk-gangtok", "MG Marg, Gangtok", "Gangtok, Sikkim", "737101", "27.338900", "88.606500", "gangtok"),
    # Tamil Nadu (in addition to Chennai already seeded)
    ("tn-coimbatore", "RS Puram, Coimbatore", "Coimbatore, Tamil Nadu", "641002", "11.016800", "76.955800", "coimbatore"),
    # Tripura
    ("tr-agartala", "Kaman Chowmuhani, Agartala", "Agartala, Tripura", "799001", "23.831500", "91.286800", "agartala"),
    # Uttar Pradesh (in addition to Noida, Greater Noida & Ghaziabad already seeded)
    ("up-lucknow", "Gomti Nagar, Lucknow", "Lucknow, Uttar Pradesh", "226010", "26.846700", "80.946200", "lucknow"),
    ("up-kanpur", "Civil Lines, Kanpur", "Kanpur, Uttar Pradesh", "208001", "26.449900", "80.331900", "kanpur"),
    ("up-varanasi", "Lanka, Varanasi", "Varanasi, Uttar Pradesh", "221005", "25.317600", "82.973900", "varanasi"),
    ("up-agra", "Sanjay Place, Agra", "Agra, Uttar Pradesh", "282002", "27.176700", "78.008100", "agra"),
    # Uttarakhand
    ("uk-dehradun", "Rajpur Road, Dehradun", "Dehradun, Uttarakhand", "248001", "30.316500", "78.032200", "dehradun"),
    # West Bengal (in addition to Kolkata already seeded)
    ("wb-siliguri", "Sevoke Road, Siliguri", "Siliguri, West Bengal", "734001", "26.727100", "88.395300", "siliguri"),
    # Union Territories
    ("ut-chandigarh", "Sector 17, Chandigarh", "Chandigarh", "160017", "30.733300", "76.779400", "chandigarh"),
    ("ut-srinagar", "Lal Chowk, Srinagar", "Srinagar, Jammu & Kashmir", "190001", "34.083700", "74.797300", "srinagar"),
    ("ut-jammu", "Gandhi Nagar, Jammu", "Jammu, Jammu & Kashmir", "180004", "32.726600", "74.857000", "jammu"),
    ("ut-leh", "Main Bazar, Leh", "Leh, Ladakh", "194101", "34.152600", "77.577100", "leh"),
    ("ut-puducherry", "White Town, Puducherry", "Puducherry", "605001", "11.941600", "79.808300", "puducherry"),
    ("ut-daman", "Nani Daman", "Daman, DNH & DD", "396210", "20.397400", "72.832800", "daman"),
    ("ut-port-blair", "Aberdeen Bazar, Port Blair", "Port Blair, Andaman & Nicobar", "744101", "11.623400", "92.726500", "port-blair"),
    ("ut-kavaratti", "Kavaratti", "Kavaratti, Lakshadweep", "682555", "10.559300", "72.635800", "kavaratti"),
]


class Command(BaseCommand):
    help = "Idempotently add LocationZones covering all 28 Indian States and 8 Union Territories."

    def handle(self, *args, **options):
        created = 0
        updated = 0
        for slug, name, city, pincode, lat, lon, z_slug in ALL_INDIA_ZONES:
            _, is_created = LocationZone.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "city": city,
                    "pincode": pincode,
                    "latitude": Decimal(lat),
                    "longitude": Decimal(lon),
                    "zomato_city_slug": z_slug,
                },
            )
            if is_created:
                created += 1
            else:
                updated += 1

        total = LocationZone.objects.count()
        self.stdout.write(
            self.style.SUCCESS(
                f"All-India zones synced: {created} created, {updated} updated | Total LocationZones: {total}"
            )
        )
