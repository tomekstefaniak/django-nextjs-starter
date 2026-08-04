import uuid

import pytest
import stripe

from billing.models import Plan


@pytest.fixture
def random_plan():
    """A unique, active Plan each call - avoids collisions between tests
    on the unique slug/stripe_price_id constraints."""
    def make(**kwargs):
        unique = uuid.uuid4().hex[:8]
        defaults = {
            "slug": f"plan-{unique}",
            "name": f"Plan {unique}",
            "stripe_price_id": f"price_{unique}",
            "stripe_product_id": f"prod_{unique}",
            "is_active": True,
        }
        defaults.update(kwargs)
        return Plan.objects.create(**defaults)
    return make


def make_stripe_subscription(
    plan, customer_id, status="active", current_period_end=1_750_000_000, cancel_at=None,
    subscription_id=None,
):
    """Builds a real stripe.Subscription (not a dict/Mock) via construct_from,
    so it behaves exactly like the SDK object _fields_from_stripe_subscription
    reads from (attribute access, subscript access, isinstance checks)."""
    data = {
        "object": "subscription",
        "id": subscription_id or f"sub_{uuid.uuid4().hex[:8]}",
        "customer": customer_id,
        "status": status,
        "cancel_at": cancel_at,
        "items": {
            "object": "list",
            "data": [{"price": {"id": plan.stripe_price_id}, "current_period_end": current_period_end}],
        },
    }
    return stripe.Subscription.construct_from(data, stripe.api_key)


def make_stripe_event(event_type, subscription=None, event_id=None):
    """Builds a real stripe.Event whose data.object is itself a real
    stripe.Subscription (via the nested "object": "subscription" marker) -
    handle_webhook_event narrows on isinstance(subscription, stripe.Subscription)."""
    data = {
        "id": event_id or f"evt_{uuid.uuid4().hex[:8]}",
        "type": event_type,
        "data": {"object": subscription or {}},
    }
    return stripe.Event.construct_from(data, stripe.api_key)
