import asyncio
from django.core.management.base import BaseCommand, CommandError

from comparator.models import AppName, Dish, LocationZone
from comparator.services.browser_worker import run_browser_lookup_async


class Command(BaseCommand):
    help = "Run the async browser-use + Playwright agent for a dish, zone, and app."

    def add_arguments(self, parser):
        parser.add_argument("--dish", required=True, help="Dish name (partial match supported)")
        parser.add_argument("--zone", required=True, help="LocationZone slug (e.g. noida-sec-62)")
        parser.add_argument(
            "--app",
            default=AppName.ZOMATO,
            choices=[AppName.ZOMATO, AppName.SWIGGY],
            help="Target app (ZOMATO or SWIGGY)",
        )

    def handle(self, *args, **options):
        dish = Dish.objects.select_related("restaurant").filter(
            name__icontains=options["dish"].strip()
        ).first()
        if not dish:
            raise CommandError(f"No dish matching '{options['dish']}'")

        zone = LocationZone.objects.filter(slug=options["zone"].strip()).first()
        if not zone:
            raise CommandError(f"Unknown LocationZone slug '{options['zone']}'")

        app_name = options["app"].strip().upper()
        self.stdout.write(
            f"Launching headless browser-use agent for '{dish.name}' ({dish.restaurant.name}) "
            f"in '{zone.name}' on {app_name}..."
        )
        result = asyncio.run(run_browser_lookup_async(dish=dish, zone=zone, app_name=app_name))
        self.stdout.write(self.style.SUCCESS(f"Worker completed: {result}"))
