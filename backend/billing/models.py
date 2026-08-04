from django.conf import settings
from django.db import models


class Plan(models.Model):
    slug = models.SlugField(max_length=100, unique=True)  # stable id, hardcoded in the frontend
    name = models.CharField(max_length=100)
    stripe_price_id = models.CharField(max_length=255, unique=True)
    stripe_product_id = models.CharField(max_length=255)  # deliberately redundant with stripe_price_id, for grouping variants
    is_active = models.BooleanField(default=True)  # offered to new subscribers; existing ones are unaffected

    def __str__(self):
        return str(self.id)


class Subscription(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        PAST_DUE = "past_due", "Past due"
        CANCELED = "canceled", "Canceled"
        UNPAID = "unpaid", "Unpaid"
        INCOMPLETE = "incomplete", "Incomplete"
        INCOMPLETE_EXPIRED = "incomplete_expired", "Incomplete expired"
        TRIALING = "trialing", "Trialing"
        PAUSED = "paused", "Paused"

    # Row only exists once a user has touched Stripe at least once (first
    # checkout) - never created eagerly, so "no row" means "never subscribed"
    # rather than doubling as a nullable extension of User
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="subscription")
    stripe_customer_id = models.CharField(max_length=255, unique=True)
    stripe_subscription_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    cancel_at_period_end = models.BooleanField(null=True, blank=True)

    def __str__(self):
        return str(self.id)


class SubscriptionEvent(models.Model):
    stripe_event_id = models.CharField(max_length=255, unique=True)  # guards against reprocessing the same webhook
    event_type = models.CharField(max_length=100)
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return str(self.id)
