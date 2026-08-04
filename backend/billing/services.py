from datetime import datetime, timezone
import logging

import stripe
from django.conf import settings

from billing.models import Plan, Subscription, SubscriptionEvent


stripe.api_key = settings.STRIPE_SECRET_KEY

logger = logging.getLogger(__name__)


class PlanNotFoundError(Exception):
    """Raised when checkout is requested for a slug with no matching active Plan."""


class NoSubscriptionError(Exception):
    """Raised when the portal is requested before the user has ever checked out."""


class AlreadySubscribedError(Exception):
    """Raised when checkout is requested but the user already has a live subscription."""


# Every status except the two "dead" ones (canceled, incomplete_expired) - a
# subscription in any of these still has Stripe attempting or continuing to
# collect payment, or could otherwise still change state. Blocks a second
# checkout - upgrading/downgrading instead goes through the billing portal
# (create_portal_session)
NON_TERMINAL_STATUSES = {
    Subscription.Status.ACTIVE,
    Subscription.Status.TRIALING,
    Subscription.Status.PAST_DUE,
    Subscription.Status.UNPAID,
    Subscription.Status.INCOMPLETE,
    Subscription.Status.PAUSED,
}


def _get_or_create_customer_id(user):
    if hasattr(user, "subscription"):
        return user.subscription.stripe_customer_id

    # First time this user has touched Stripe - the row is created here,
    # right alongside the customer, so it never exists without an id (see
    # Subscription model: "no row" means "never subscribed")
    customer = stripe.Customer.create(email=user.email)
    Subscription.objects.create(user=user, stripe_customer_id=customer.id)
    return customer.id


def create_checkout_session(user, plan_slug):
    if hasattr(user, "subscription") and user.subscription.status in NON_TERMINAL_STATUSES:
        raise AlreadySubscribedError()

    try:
        plan = Plan.objects.get(slug=plan_slug, is_active=True)
    except Plan.DoesNotExist:
        raise PlanNotFoundError()

    customer_id = _get_or_create_customer_id(user)

    session = stripe.checkout.Session.create(
        customer=customer_id,
        mode="subscription",
        line_items=[{"price": plan.stripe_price_id, "quantity": 1}],
        success_url=f"{settings.APP_URL}/checkout/return?checkout=success",
        cancel_url=f"{settings.APP_URL}/checkout/return?checkout=cancelled",
    )
    return session.url


def create_portal_session(user):
    if not hasattr(user, "subscription"):
        raise NoSubscriptionError()

    session = stripe.billing_portal.Session.create(
        customer=user.subscription.stripe_customer_id,
        return_url=f"{settings.APP_URL}/portal/return",
    )
    return session.url


def update_customer_email(user) -> None:
    if not hasattr(user, "subscription"):
        return

    stripe.Customer.modify(user.subscription.stripe_customer_id, email=user.email)


def sync_subscription_for_user(user) -> None:
    if not hasattr(user, "subscription"):
        return

    _sync_subscription_by_customer_id(user.subscription.stripe_customer_id)


def handle_webhook_event(event: stripe.Event) -> None:
    try:
        if not SubscriptionEvent.objects.filter(stripe_event_id=event["id"]).exists():
            SubscriptionEvent.objects.create(
                stripe_event_id=event["id"],
                event_type=event["type"],
                payload=event.to_dict(for_json=True),
            )

            if event.type not in (
                "customer.subscription.created",
                "customer.subscription.updated",
                "customer.subscription.deleted",
            ):
                return

            subscription = event.data.object
            if not isinstance(subscription, stripe.Subscription):
                raise ValueError(
                    f"Expected a Subscription object on event {event['id']}, got {type(subscription)}"
                )


            # Stripe doesn't guarantee webhook delivery order, and by the time an event
            # arrives it may already be stale - so instead of trusting the payload, this
            # just uses the event as a signal to go re-read whatever Stripe's current
            # state actually is right now
            _sync_subscription_by_customer_id(subscription.customer)

    except Exception:
        logger.exception("Failed to handle webhook event %s", event["id"])


def _fields_from_stripe_subscription(subscription: stripe.Subscription) -> dict:
    # Single-item subscriptions only - the period lives on the item, not the sub
    item = subscription["items"].data[0]
    plan = Plan.objects.filter(stripe_price_id=item.price.id).first()

    if plan is None:
        logger.error(
            "No Plan matches stripe_price_id %s for customer %s",
            item.price.id, subscription.customer,
        )

    return {
        "stripe_subscription_id": subscription.id,
        "plan": plan,
        "status": subscription.status,
        "current_period_end": datetime.fromtimestamp(item.current_period_end, tz=timezone.utc),
        "cancel_at_period_end": subscription.cancel_at is not None,
    }


def _sync_subscription_by_customer_id(customer_id: str) -> None:
    # status="all" - a canceled subscription is still "the current state" for
    # a customer.subscription.deleted event, but list() hides canceled ones by default.
    # limit=1 relies on Stripe's list endpoints always ordering newest-created first
    subscriptions = stripe.Subscription.list(customer=customer_id, status="all", limit=1)
    if subscriptions.data:
        subscription = subscriptions.data[0]
        Subscription.objects.filter(stripe_customer_id=subscription.customer).update(
            **_fields_from_stripe_subscription(subscription)
        )


def sync_all_subscriptions() -> None:
    """Re-sync every locally-known subscription from Stripe in one paginated list call.

    Used by the periodic sync_subscriptions command - this is one call for everyone 
    instead of one per user like _sync_subscription_by_customer_id.
    """

    # status="all" - see _sync_subscription_by_customer_id for why. Newest-first
    # ordering means the first hit per customer here is always the current one
    latest_by_customer_id = {}
    for subscription in stripe.Subscription.list(status="all", limit=100).auto_paging_iter():
        latest_by_customer_id.setdefault(subscription.customer, subscription)

    for customer_id, subscription in latest_by_customer_id.items():
        updated = Subscription.objects.filter(stripe_customer_id=customer_id).update(
            **_fields_from_stripe_subscription(subscription)
        )
        if not updated:
            logger.error("Stripe subscription for unknown customer %s - no local Subscription row", customer_id)
