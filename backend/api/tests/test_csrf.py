import pytest
from django.contrib.auth.hashers import make_password
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from users.models import User
from users.tests.conftest import random_email, random_password


def test_csrf_endpoint_sets_the_cookie(client):
    response = client.get(reverse("csrf"))

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert "csrftoken" in response.cookies


@pytest.mark.django_db
def test_priming_the_cookie_lets_an_authenticated_write_pass_csrf(random_email, random_password):
    email = random_email()
    password = random_password()
    User.objects.create_user(email=email, password_hash=make_password(password))

    # enforce_csrf_checks=True - the test client skips CSRF by default
    client = APIClient(enforce_csrf_checks=True)

    first_token = client.get(reverse("csrf")).cookies["csrftoken"].value
    login = client.post(
        reverse("login"),
        {"email": email, "password": password},
        HTTP_X_CSRFTOKEN=first_token,
    )
    assert login.status_code == status.HTTP_200_OK

    # login() rotates the CSRF secret, so the token used to log in is now stale
    stale = client.post(reverse("logout"), HTTP_X_CSRFTOKEN=first_token)
    assert stale.status_code == status.HTTP_403_FORBIDDEN

    second_token = client.get(reverse("csrf")).cookies["csrftoken"].value

    # A different way to fail the check than `stale` above - nothing to compare at all
    no_token = client.post(reverse("logout"))
    assert no_token.status_code == status.HTTP_403_FORBIDDEN

    # Same request as no_token, only difference is the token - isolates the token as the cause of the 403s above
    primed = client.post(reverse("logout"), HTTP_X_CSRFTOKEN=second_token)
    assert primed.status_code == status.HTTP_200_OK
