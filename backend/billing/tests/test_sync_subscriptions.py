from unittest.mock import patch

import pytest
from django.core.management import call_command

from billing.models import Subscription
from billing.tests.conftest import make_stripe_subscription, random_plan
from users.models import User


@pytest.mark.django_db
def test_sync_subscriptions_command_syncs_every_known_customer(random_plan):
    plan = random_plan()
    user = User.objects.create_user(email="a@example.com")
    Subscription.objects.create(user=user, stripe_customer_id="cus_a")
    stripe_subscription = make_stripe_subscription(plan, "cus_a", status="active")

    with patch("stripe.Subscription.list") as list_subscriptions:
        list_subscriptions.return_value.auto_paging_iter.return_value = [stripe_subscription]
        call_command("sync_subscriptions")

    assert Subscription.objects.get(user=user).status == "active"
