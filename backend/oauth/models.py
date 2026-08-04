from django.conf import settings
from django.db import models


class SocialAccount(models.Model):
    class Provider(models.TextChoices):
        GOOGLE = "google", "Google"
        GITHUB = "github", "GitHub"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="social_accounts",
    )
    provider = models.CharField(max_length=20, choices=Provider.choices)
    uid = models.CharField(max_length=255)  # provider's stable id (Google `sub`, GitHub `id`)
    email = models.EmailField()  # the address this provider reported, shown to the user
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # A provider-side account maps to exactly one row - the same Google
            # account can't be linked to two different users
            models.UniqueConstraint(fields=["provider", "uid"], name="uq_provider_uid"),
            # A user has at most one account per provider
            models.UniqueConstraint(fields=["user", "provider"], name="uq_user_provider"),
        ]

    def __str__(self):
        return str(self.id)
