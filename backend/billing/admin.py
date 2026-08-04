from django.contrib import admin
from unfold.admin import ModelAdmin

from billing.models import Plan, Subscription, SubscriptionEvent


@admin.register(Plan)
class PlanAdmin(ModelAdmin):
    list_display = ("id", "name", "slug", "stripe_price_id", "stripe_product_id", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "slug", "stripe_price_id")


@admin.register(Subscription)
class SubscriptionAdmin(ModelAdmin):
    list_display = ("id", "user", "stripe_customer_id", "stripe_subscription_id", "plan", "status", "current_period_end", "cancel_at_period_end")
    list_filter = ("status", "plan")
    search_fields = ("user__email", "stripe_customer_id", "stripe_subscription_id")

    # Rows are created lazily on first checkout, never here (see Subscription
    # model comment) - user/stripe_customer_id are that row's identity and
    # shouldn't be reassigned by hand. The rest normally mirrors Stripe via
    # webhooks but stays editable as a manual escape hatch for a missed or
    # failed webhook
    readonly_fields = (
        "user",
        "stripe_customer_id",
    )

    def has_add_permission(self, request):
        return False


@admin.register(SubscriptionEvent)
class SubscriptionEventAdmin(ModelAdmin):
    list_display = ("id", "event_type", "stripe_event_id", "created_at")
    list_filter = ("event_type",)
    search_fields = ("stripe_event_id",)
    readonly_fields = ("stripe_event_id", "event_type", "payload", "created_at")

    def has_add_permission(self, request):
        return False
