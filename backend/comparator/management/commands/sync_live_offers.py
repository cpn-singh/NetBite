from django.core.management.base import BaseCommand
from comparator.services.auto_sync import run_auto_discovery_sync


class Command(BaseCommand):
    help = "Automatically fetch, AI-extract, validate, and sync promo coupons from offer feeds."

    def handle(self, *args, **options):
        summary = run_auto_discovery_sync(force=True)
        self.stdout.write(
            self.style.SUCCESS(
                f"Auto-sync complete: processed={summary.get('processed', 0)}, "
                f"live={summary.get('live_updated', 0)}, staged={summary.get('staged', 0)}, "
                f"errors={summary.get('errors', 0)}"
            )
        )
