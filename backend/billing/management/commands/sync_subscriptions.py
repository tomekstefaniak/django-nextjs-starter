from django.core.management.base import BaseCommand

from billing.services import sync_all_subscriptions


class Command(BaseCommand):
    help = "Re-sync every locally-known subscription from Stripe (one paginated list call)"

    def handle(self, *args, **options):
        sync_all_subscriptions()
        self.stdout.write("Synced")
