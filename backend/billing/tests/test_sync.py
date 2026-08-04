import logging
from unittest.mock import patch

import pytest
from django.urls import reverse
from rest_framework import status

from billing.models import Subscription
from billing.services import sync_all_subscriptions
from billing.tests.conftest import make_stripe_subscription, random_plan
from users.models import User
from users.tests.conftest import random_email, random_password, register_user


@pytest.mark.django_db
def test_sync_view_before_ever_subscribing_is_a_noop(client, random_email, random_password):
    register_user(client, random_email(), random_password())

    with patch("stripe.Subscription.list") as list_subscriptions:
        response = client.post(reverse("sync"))

    assert response.status_code == status.HTTP_204_NO_CONTENT
    list_subscriptions.assert_not_called()  # No customer id to sync with yet


@pytest.mark.django_db
def test_sync_view_writes_back_the_latest_stripe_state(client, random_email, random_password, random_plan):
    email = random_email()
    register_user(client, email, random_password())
    plan = random_plan()
    user = User.objects.get(email=email)
    Subscription.objects.create(user=user, stripe_customer_id="cus_123")
    stripe_subscription = make_stripe_subscription(plan, "cus_123", status="active", cancel_at=1_800_000_000)

    with patch("stripe.Subscription.list") as list_subscriptions:
        list_subscriptions.return_value.data = [stripe_subscription]
        response = client.post(reverse("sync"))

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert list_subscriptions.call_args.kwargs == {"customer": "cus_123", "status": "all", "limit": 1}

    subscription = Subscription.objects.get(user=user)
    assert subscription.plan == plan
    assert subscription.status == "active"
    assert subscription.cancel_at_period_end is True  # cancel_at was set


@pytest.mark.django_db
def test_sync_view_requires_authentication(client):
    response = client.post(reverse("sync"))

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_sync_with_no_matching_plan_clears_the_plan_and_logs_an_error(
    client, random_email, random_password, random_plan, caplog
):
    email = random_email()
    register_user(client, email, random_password())
    plan = random_plan()
    user = User.objects.get(email=email)
    Subscription.objects.create(user=user, stripe_customer_id="cus_123", plan=plan)
    # price id doesn't match any local Plan
    stripe_subscription = make_stripe_subscription(plan, "cus_123")
    stripe_subscription["items"].data[0].price.id = "price_unknown"

    with patch("stripe.Subscription.list") as list_subscriptions, caplog.at_level(logging.ERROR):
        list_subscriptions.return_value.data = [stripe_subscription]
        client.post(reverse("sync"))

    assert Subscription.objects.get(user=user).plan is None
    assert "price_unknown" in caplog.text


@pytest.mark.django_db
def test_sync_all_subscriptions_updates_every_known_customer(random_plan):
    plan = random_plan()
    user_a = User.objects.create_user(email="a@example.com")
    user_b = User.objects.create_user(email="b@example.com")
    Subscription.objects.create(user=user_a, stripe_customer_id="cus_a")
    Subscription.objects.create(user=user_b, stripe_customer_id="cus_b")

    sub_a = make_stripe_subscription(plan, "cus_a", status="active")
    sub_b = make_stripe_subscription(plan, "cus_b", status="past_due")

    with patch("stripe.Subscription.list") as list_subscriptions:
        list_subscriptions.return_value.auto_paging_iter.return_value = [sub_a, sub_b]
        sync_all_subscriptions()

    assert list_subscriptions.call_args.kwargs == {"status": "all", "limit": 100}
    assert Subscription.objects.get(user=user_a).status == "active"
    assert Subscription.objects.get(user=user_b).status == "past_due"


@pytest.mark.django_db
def test_sync_all_subscriptions_keeps_only_the_newest_per_customer(random_plan):
    plan = random_plan()
    user = User.objects.create_user(email="a@example.com")
    Subscription.objects.create(user=user, stripe_customer_id="cus_a")

    # Newest-first ordering is what Stripe guarantees - the second entry for
    # the same customer must be ignored, not overwrite the first
    newest = make_stripe_subscription(plan, "cus_a", status="active")
    older = make_stripe_subscription(plan, "cus_a", status="canceled")

    with patch("stripe.Subscription.list") as list_subscriptions:
        list_subscriptions.return_value.auto_paging_iter.return_value = [newest, older]
        sync_all_subscriptions()
    
    assert Subscription.objects.get(user=user).status == "active"


@pytest.mark.django_db
def test_sync_all_subscriptions_logs_an_error_for_an_unknown_customer(random_plan, caplog):
    plan = random_plan()
    stripe_subscription = make_stripe_subscription(plan, "cus_unknown")

    with patch("stripe.Subscription.list") as list_subscriptions, caplog.at_level(logging.ERROR):
        list_subscriptions.return_value.auto_paging_iter.return_value = [stripe_subscription]
        sync_all_subscriptions()

    assert "cus_unknown" in caplog.text
