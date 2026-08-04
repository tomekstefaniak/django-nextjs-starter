import pytest
from django.urls import reverse
from rest_framework import status

from billing.models import Subscription
from billing.tests.conftest import random_plan
from users.models import User
from users.tests.conftest import random_email, random_password, register_user


@pytest.mark.django_db
def test_subscription_before_ever_subscribing_is_not_found(client, random_email, random_password):
    register_user(client, random_email(), random_password())

    response = client.get(reverse("subscription"))

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_subscription_returns_the_current_plan_and_status(client, random_email, random_password, random_plan):
    email = random_email()
    register_user(client, email, random_password())
    plan = random_plan()
    user = User.objects.get(email=email)
    Subscription.objects.create(
        user=user, stripe_customer_id="cus_123", plan=plan,
        status=Subscription.Status.ACTIVE, cancel_at_period_end=False,
    )

    response = client.get(reverse("subscription"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["plan"]["slug"] == plan.slug
    assert response.data["status"] == "active"
    assert response.data["cancel_at_period_end"] is False


@pytest.mark.django_db
def test_subscription_requires_authentication(client):
    response = client.get(reverse("subscription"))

    assert response.status_code == status.HTTP_403_FORBIDDEN
