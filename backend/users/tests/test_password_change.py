import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from users.models import User
from users.tests.conftest import register_user


@pytest.mark.django_db
def test_change_with_correct_old_password_sets_the_new_one(client, random_email, random_password):
    email = random_email()
    old_password = random_password()
    new_password = random_password()
    register_user(client, email, old_password)

    response = client.post(reverse("password_change"), {
        "old_password": old_password,
        "new_password": new_password,
    })
    assert response.status_code == status.HTTP_200_OK

    user = User.objects.get(email=email)
    assert user.check_password(new_password)
    assert not user.check_password(old_password)


@pytest.mark.django_db
def test_change_with_wrong_old_password_is_rejected(client, random_email, random_password):
    email = random_email()
    old_password = random_password()
    register_user(client, email, old_password)

    response = client.post(reverse("password_change"), {
        "old_password": "definitely-the-wrong-password",
        "new_password": random_password(),
    })
    assert response.status_code == status.HTTP_403_FORBIDDEN

    assert User.objects.get(email=email).check_password(old_password)  # Password is untouched


@pytest.mark.django_db
def test_change_with_weak_new_password_is_rejected(client, random_email, random_password):
    email = random_email()
    old_password = random_password()
    register_user(client, email, old_password)

    response = client.post(reverse("password_change"), {
        "old_password": old_password,
        "new_password": "weak",
    })
    assert response.status_code == status.HTTP_400_BAD_REQUEST

    assert User.objects.get(email=email).check_password(old_password)  # Password is untouched


@pytest.mark.django_db
def test_change_without_a_session_is_rejected(client, random_email, random_password):
    # An unrelated, existing user - an unauthenticated request must not touch their password
    other_email = random_email()
    other_password = random_password()
    register_user(APIClient(), other_email, other_password)

    response = client.post(reverse("password_change"), {
        "old_password": random_password(),
        "new_password": random_password(),
    })
    assert response.status_code == status.HTTP_403_FORBIDDEN

    assert User.objects.get(email=other_email).check_password(other_password)  # Unrelated user's password is untouched


@pytest.mark.django_db
def test_change_keeps_the_current_session_logged_in(client, random_email, random_password):
    email = random_email()
    old_password = random_password()
    new_password = random_password()
    register_user(client, email, old_password)

    client.post(reverse("password_change"), {
        "old_password": old_password,
        "new_password": new_password,
    })

    me = client.get(reverse("me"))
    assert me.status_code == status.HTTP_200_OK  # update_session_auth_hash kept this session alive


@pytest.mark.django_db
def test_change_revokes_other_sessions(client, random_email, random_password):
    email = random_email()
    old_password = random_password()
    new_password = random_password()

    other_client = APIClient()
    register_user(other_client, email, old_password)  # A second, independent session for the same user

    client.post(reverse("login"), {"email": email, "password": old_password})

    client.post(reverse("password_change"), {
        "old_password": old_password,
        "new_password": new_password,
    })

    me_other = other_client.get(reverse("me"))
    assert me_other.status_code == status.HTTP_403_FORBIDDEN  # The other session was revoked by the change
