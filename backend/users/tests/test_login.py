import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from users.tests.conftest import register_user


@pytest.mark.django_db
def test_login_with_correct_credentials_logs_in(client, random_email, random_password):
    email = random_email()
    password = random_password()
    register_user(APIClient(), email, password)  # Separate client - registration itself already logs in

    response = client.post(reverse("login"), {
        "email": email,
        "password": password,
    })
    assert response.status_code == status.HTTP_200_OK

    me = client.get(reverse("me"))
    assert me.status_code == status.HTTP_200_OK  # Session was created by the login
    assert me.data["email"] == email


@pytest.mark.django_db
def test_login_with_wrong_password_is_rejected(client, random_email, random_password):
    email = random_email()
    register_user(APIClient(), email, random_password())

    response = client.post(reverse("login"), {
        "email": email,
        "password": "definitely-the-wrong-password",
    })
    assert response.status_code == status.HTTP_401_UNAUTHORIZED

    me = client.get(reverse("me"))
    assert me.status_code == status.HTTP_403_FORBIDDEN  # No session was created


@pytest.mark.django_db
def test_login_with_unknown_email_is_rejected(client, random_email, random_password):
    response = client.post(reverse("login"), {
        "email": random_email(),
        "password": random_password(),
    })
    # Same 401 as a wrong password, so the response can't be used to tell
    # a wrong password apart from an unregistered email
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_login_email_is_case_insensitive(client, random_email, random_password):
    email = random_email()
    password = random_password()
    register_user(APIClient(), email, password)

    response = client.post(reverse("login"), {
        "email": email.upper(),
        "password": password,
    })
    assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
def test_logout_logs_out(client, random_email, random_password):
    register_user(client, random_email(), random_password())

    response = client.post(reverse("logout"))
    assert response.status_code == status.HTTP_200_OK

    me = client.get(reverse("me"))
    assert me.status_code == status.HTTP_403_FORBIDDEN  # Session was cleared


@pytest.mark.django_db
def test_logout_without_a_session_still_succeeds(client):
    response = client.post(reverse("logout"))
    assert response.status_code == status.HTTP_200_OK
