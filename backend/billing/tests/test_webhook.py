import logging
from unittest.mock import patch

import pytest
import stripe
from django.urls import reverse
from rest_framework import status

from billing.models import Subscription, SubscriptionEvent
from billing.services import handle_webhook_event
from billing.tests.conftest import make_stripe_event, make_stripe_subscription, random_plan
from users.models import User


@pytest.mark.django_db
def test_webhook_view_acks_and_defers_processing_to_response_close(client):
    event = stripe.Event.construct_from({"id": "evt_1", "type": "ping", "data": {"object": {}}}, "sk_test")

    # The test client's WSGI handler closes the response as part of the same
    # call, so the deferred closer has already fired by the time post() returns -
    # what's under test is that it fired at all, and with the right event
    with patch("stripe.Webhook.construct_event", return_value=event), \
         patch("billing.views.handle_webhook_event") as handle_event:
        response = client.post(reverse("webhook"), data=b"{}", content_type="application/json")

    assert response.status_code == status.HTTP_200_OK
    handle_event.assert_called_once_with(event)


@pytest.mark.django_db
def test_webhook_view_rejects_a_bad_signature(client):
    with patch("stripe.Webhook.construct_event", side_effect=stripe.error.SignatureVerificationError("bad", "sig")):
        response = client.post(reverse("webhook"), data=b"{}", content_type="application/json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_handle_webhook_event_syncs_from_the_customer_id_not_the_payload(random_plan):
    plan = random_plan()
    user = User.objects.create_user(email="a@example.com")
    Subscription.objects.create(user=user, stripe_customer_id="cus_123")

    # Payload reports a stale status - handler re-reads current state instead of trusting it
    stale_subscription = make_stripe_subscription(plan, "cus_123", status="active")
    event = make_stripe_event("customer.subscription.updated", stale_subscription)
    fresh_subscription = make_stripe_subscription(plan, "cus_123", status="past_due")

    with patch("stripe.Subscription.list") as list_subscriptions:
        list_subscriptions.return_value.data = [fresh_subscription]
        handle_webhook_event(event)

    assert list_subscriptions.call_args.kwargs == {"customer": "cus_123", "status": "all", "limit": 1}
    assert Subscription.objects.get(user=user).status == "past_due"  # The fresh value, not the payload's


@pytest.mark.django_db
def test_handle_webhook_event_records_the_event_once(random_plan):
    plan = random_plan()
    subscription = make_stripe_subscription(plan, "cus_123")
    event = make_stripe_event("customer.subscription.created", subscription, event_id="evt_dedup")

    with patch("stripe.Subscription.list") as list_subscriptions:
        list_subscriptions.return_value.data = []
        handle_webhook_event(event)

    stored = SubscriptionEvent.objects.get(stripe_event_id="evt_dedup")
    assert stored.event_type == "customer.subscription.created"


@pytest.mark.django_db
def test_handle_webhook_event_is_deduped_on_replay(random_plan):
    plan = random_plan()
    subscription = make_stripe_subscription(plan, "cus_123")
    event = make_stripe_event("customer.subscription.created", subscription, event_id="evt_dedup")

    with patch("stripe.Subscription.list") as list_subscriptions:
        list_subscriptions.return_value.data = []
        handle_webhook_event(event)
        handle_webhook_event(event)  # Stripe redelivery of the same event id

    assert SubscriptionEvent.objects.filter(stripe_event_id="evt_dedup").count() == 1
    assert list_subscriptions.call_count == 1  # Second delivery never re-synced


@pytest.mark.django_db
def test_handle_webhook_event_ignores_unrelated_event_types(random_plan):
    event = make_stripe_event("invoice.paid", event_id="evt_unrelated")

    with patch("stripe.Subscription.list") as list_subscriptions:
        handle_webhook_event(event)

    list_subscriptions.assert_not_called()
    assert SubscriptionEvent.objects.filter(stripe_event_id="evt_unrelated").exists()  # Still logged


@pytest.mark.django_db
def test_handle_webhook_event_swallows_exceptions_and_logs(caplog):
    event = make_stripe_event("customer.subscription.created", {"not": "a subscription"}, event_id="evt_bad")

    with caplog.at_level(logging.ERROR):
        handle_webhook_event(event)  # Must not raise - deferred call would be silently dropped otherwise

    assert "evt_bad" in caplog.text
