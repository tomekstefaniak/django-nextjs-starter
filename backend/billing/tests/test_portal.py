from unittest.mock import patch

import pytest
from django.urls import reverse
from rest_framework import status

from billing.models import Subscription
from users.models import User
from users.tests.conftest import random_email, random_password, register_user


@pytest.mark.django_db
def test_portal_returns_the_session_url(client, random_email, random_password):
    email = random_email()
    register_user(client, email, random_password())
    user = User.objects.get(email=email)
    Subscription.objects.create(user=user, stripe_customer_id="cus_123")

    with patch("stripe.billing_portal.Session.create") as create_session:
        create_session.return_value.url = "https://billing.stripe.com/session_123"
        response = client.post(reverse("portal"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["url"] == "https://billing.stripe.com/session_123"
    assert create_session.call_args.kwargs["customer"] == "cus_123"


@pytest.mark.django_db
def test_portal_before_ever_subscribing_is_not_found(client, random_email, random_password):
    register_user(client, random_email(), random_password())

    response = client.post(reverse("portal"))

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_portal_requires_authentication(client):
    response = client.post(reverse("portal"))

    assert response.status_code == status.HTTP_403_FORBIDDEN
