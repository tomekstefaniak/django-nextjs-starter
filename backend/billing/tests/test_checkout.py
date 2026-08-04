from unittest.mock import patch

import pytest
from django.urls import reverse
from rest_framework import status

from billing.models import Subscription
from billing.services import NON_TERMINAL_STATUSES
from billing.tests.conftest import random_plan
from users.models import User
from users.tests.conftest import random_email, random_password, register_user


@pytest.mark.django_db
def test_checkout_creates_a_customer_and_returns_the_session_url(client, random_email, random_password, random_plan):
    register_user(client, random_email(), random_password())
    plan = random_plan()

    with patch("stripe.Customer.create") as create_customer, patch("stripe.checkout.Session.create") as create_session:
        create_customer.return_value.id = "cus_123"
        create_session.return_value.url = "https://checkout.stripe.com/session_123"

        response = client.post(reverse("checkout"), {"plan_slug": plan.slug})

    assert response.status_code == status.HTTP_200_OK
    assert response.data["url"] == "https://checkout.stripe.com/session_123"

    # Row created alongside the Stripe customer, not eagerly at registration
    subscription = Subscription.objects.get()
    assert subscription.stripe_customer_id == "cus_123"

    create_session.assert_called_once()
    assert create_session.call_args.kwargs["customer"] == "cus_123"
    assert create_session.call_args.kwargs["line_items"] == [{"price": plan.stripe_price_id, "quantity": 1}]


@pytest.mark.django_db
def test_checkout_reuses_the_existing_customer_id(client, random_email, random_password, random_plan):
    email = random_email()
    register_user(client, email, random_password())
    plan = random_plan()
    user = User.objects.get(email=email)
    Subscription.objects.create(user=user, stripe_customer_id="cus_existing")

    with patch("stripe.Customer.create") as create_customer, patch("stripe.checkout.Session.create") as create_session:
        create_session.return_value.url = "https://checkout.stripe.com/session_123"

        response = client.post(reverse("checkout"), {"plan_slug": plan.slug})

    assert response.status_code == status.HTTP_200_OK
    create_customer.assert_not_called()  # No second Stripe customer created
    assert create_session.call_args.kwargs["customer"] == "cus_existing"
    assert Subscription.objects.count() == 1


@pytest.mark.django_db
def test_checkout_with_an_unknown_plan_slug_is_not_found(client, random_email, random_password):
    register_user(client, random_email(), random_password())

    response = client.post(reverse("checkout"), {"plan_slug": "does-not-exist"})

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert not Subscription.objects.exists()  # No customer was created either


@pytest.mark.django_db
def test_checkout_with_an_inactive_plan_is_not_found(client, random_email, random_password, random_plan):
    plan = random_plan(is_active=False)
    register_user(client, random_email(), random_password())

    response = client.post(reverse("checkout"), {"plan_slug": plan.slug})

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
@pytest.mark.parametrize("blocking_status", sorted(NON_TERMINAL_STATUSES))
def test_checkout_is_refused_while_a_subscription_is_still_live(
    client, random_email, random_password, random_plan, blocking_status
):
    email = random_email()
    register_user(client, email, random_password())
    plan = random_plan()
    user = User.objects.get(email=email)
    Subscription.objects.create(user=user, stripe_customer_id="cus_existing", status=blocking_status)

    response = client.post(reverse("checkout"), {"plan_slug": plan.slug})

    assert response.status_code == status.HTTP_409_CONFLICT


@pytest.mark.django_db
@pytest.mark.parametrize("dead_status", [Subscription.Status.CANCELED, Subscription.Status.INCOMPLETE_EXPIRED])
def test_checkout_is_allowed_again_once_the_previous_subscription_is_dead(
    client, random_email, random_password, random_plan, dead_status
):
    email = random_email()
    register_user(client, email, random_password())
    plan = random_plan()
    user = User.objects.get(email=email)
    Subscription.objects.create(user=user, stripe_customer_id="cus_existing", status=dead_status)

    with patch("stripe.checkout.Session.create") as create_session:
        create_session.return_value.url = "https://checkout.stripe.com/session_123"
        response = client.post(reverse("checkout"), {"plan_slug": plan.slug})

    assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
def test_checkout_requires_authentication(client, random_plan):
    plan = random_plan()

    response = client.post(reverse("checkout"), {"plan_slug": plan.slug})

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_checkout_requires_a_plan_slug(client, random_email, random_password):
    register_user(client, random_email(), random_password())

    response = client.post(reverse("checkout"), {})

    assert response.status_code == status.HTTP_400_BAD_REQUEST
