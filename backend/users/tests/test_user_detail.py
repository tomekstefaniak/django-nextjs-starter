import pytest
from django.urls import reverse
from rest_framework import status

from users.models import User
from users.tests.conftest import register_user


@pytest.mark.django_db
def test_me_returns_current_user_details(client, random_email, random_password):
    email = random_email()
    register_user(client, email, random_password())

    response = client.get(reverse("me"))
    assert response.status_code == status.HTTP_200_OK
    assert response.data["email"] == email
    assert response.data["has_usable_password"] is True  # Registered with a password, not via OAuth


@pytest.mark.django_db
def test_me_without_a_session_is_rejected(client):
    response = client.get(reverse("me"))
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_me_reports_no_usable_password_for_a_passwordless_account(client):
    # Mirrors how OAuth-only signups are created (oauth.services.resolve_social_login) -
    # create_user with no password_hash sets an unusable password
    user = User.objects.create_user(email="oauth-only@example.com")
    client.force_login(user)

    response = client.get(reverse("me"))
    assert response.status_code == status.HTTP_200_OK
    assert response.data["has_usable_password"] is False
