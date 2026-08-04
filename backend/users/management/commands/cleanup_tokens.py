from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from users.models import (
    AccountDeletionToken,
    EmailChangeToken,
    EmailVerificationToken,
    PasswordResetToken,
)

# Each model's own is_expired() encodes the same "created_at + ttl" rule, but
# that's an instance method - can't be used to build a queryset filter, so the
# TTL setting is looked up again here per model to compute a cutoff timestamp
TOKEN_MODELS_AND_TTL_SETTINGS = [
    (EmailVerificationToken, "EMAIL_VERIFICATION_TOKEN_TTL_MINUTES"),
    (EmailChangeToken, "EMAIL_CHANGE_TOKEN_TTL_MINUTES"),
    (PasswordResetToken, "PASSWORD_RESET_TOKEN_TTL_MINUTES"),
    (AccountDeletionToken, "ACCOUNT_DELETION_TOKEN_TTL_MINUTES"),
]


class Command(BaseCommand):
    help = "Delete expired single-use tokens (verification/email-change/reset/deletion)"

    def handle(self, *args, **options):
        now = timezone.now()

        for model, ttl_setting in TOKEN_MODELS_AND_TTL_SETTINGS:
            ttl = timedelta(minutes=getattr(settings, ttl_setting))
            cutoff = now - ttl
            deleted, _ = model.objects.filter(created_at__lt=cutoff).delete()
            self.stdout.write(f"{model.__name__}: deleted {deleted}")
