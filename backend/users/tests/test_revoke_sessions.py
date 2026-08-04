import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from users.models import User
from users.tests.conftest import register_user


@pytest.mark.django_db
def test_revoke_keeps_the_current_session_logged_in(client, random_email, random_password):
    email = random_email()
    register_user(client, email, random_password())

    response = client.post(reverse("revoke_sessions"))
    assert response.status_code == status.HTTP_200_OK

    me = client.get(reverse("me"))
    assert me.status_code == status.HTTP_200_OK  # The calling session survives its own revoke


@pytest.mark.django_db
def test_revoke_logs_out_other_sessions(client, random_email, random_password):
    email = random_email()
    password = random_password()

    other_client = APIClient()
    register_user(other_client, email, password)  # A second, independent session for the same user

    client.post(reverse("login"), {"email": email, "password": password})

    client.post(reverse("revoke_sessions"))

    me_other = other_client.get(reverse("me"))
    assert me_other.status_code == status.HTTP_403_FORBIDDEN  # The other session was revoked

    me_this = client.get(reverse("me"))
    assert me_this.status_code == status.HTTP_200_OK  # But the calling client stays logged in


@pytest.mark.django_db
def test_revoke_without_a_session_is_rejected(client, random_email, random_password):
    # An unrelated, existing user with another active session - an unauthenticated
    # request must not be able to revoke anyone's sessions
    other_email = random_email()
    other_password = random_password()
    other_client = APIClient()
    register_user(other_client, other_email, other_password)

    response = client.post(reverse("revoke_sessions"))
    assert response.status_code == status.HTTP_403_FORBIDDEN

    me_other = other_client.get(reverse("me"))
    assert me_other.status_code == status.HTTP_200_OK  # Unrelated user's session is untouched
