import uuid

import pytest
from django.conf import settings
from django.core import mail
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from users.models import PasswordResetToken, User
from users.tests.conftest import expire_token, extract_confirm_token, register_user


@pytest.mark.django_db
def test_reset_request_sends_confirmation_email(client, random_email, random_password):
    email = random_email()
    register_user(client, email, random_password())

    response = client.post(reverse("password_reset"), {"email": email})
    assert response.status_code == status.HTTP_200_OK

    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [email]
    assert PasswordResetToken.objects.filter(user__email=email).exists()


@pytest.mark.django_db
def test_reset_request_unknown_email_silently_no_ops(client, random_email):
    response = client.post(reverse("password_reset"), {"email": random_email()})
    assert response.status_code == status.HTTP_200_OK  # Same 200 as a known email

    assert len(mail.outbox) == 0  # No confirmation email was sent
    assert not PasswordResetToken.objects.exists()  # No reset token was created


@pytest.mark.django_db
def test_confirm_sets_the_new_password_and_logs_in(client, random_email, random_password):
    email = random_email()
    old_password = random_password()
    new_password = random_password()
    register_user(client, email, old_password)

    client.post(reverse("password_reset"), {"email": email})
    token = extract_confirm_token(mail.outbox[-1].body, "password/reset/confirm")
    mail.outbox.clear()  # Drop the reset-link email, so the outbox below holds only the notification

    response = client.post(reverse("password_reset_confirm", args=[token]), {"password": new_password})
    assert response.status_code == status.HTTP_200_OK

    user = User.objects.get(email=email)
    assert user.check_password(new_password)  # New password took effect
    assert not user.check_password(old_password)  # Old password no longer works

    me = client.get(reverse("me"))
    assert me.status_code == status.HTTP_200_OK  # The confirming client is signed back in

    assert len(mail.outbox) == 1  # The account owner is notified their password was reset
    assert mail.outbox[0].to == [email]


@pytest.mark.django_db
def test_confirm_with_weak_new_password_is_rejected(client, random_email, random_password):
    email = random_email()
    old_password = random_password()
    register_user(client, email, old_password)

    client.post(reverse("password_reset"), {"email": email})
    token = extract_confirm_token(mail.outbox[-1].body, "password/reset/confirm")

    response = client.post(reverse("password_reset_confirm", args=[token]), {"password": "weak"})
    assert response.status_code == status.HTTP_400_BAD_REQUEST

    user = User.objects.get(email=email)
    assert user.check_password(old_password)  # Password was left untouched


@pytest.mark.django_db
def test_confirm_revokes_other_sessions_but_keeps_this_one(client, random_email, random_password):
    email = random_email()
    old_password = random_password()
    new_password = random_password()

    other_client = APIClient()
    register_user(other_client, email, old_password)  # A second, independent session for the same user

    client.post(reverse("login"), {"email": email, "password": old_password})

    client.post(reverse("password_reset"), {"email": email})
    token = extract_confirm_token(mail.outbox[-1].body, "password/reset/confirm")
    client.post(reverse("password_reset_confirm", args=[token]), {"password": new_password})

    me_other = other_client.get(reverse("me"))
    assert me_other.status_code == status.HTTP_403_FORBIDDEN  # The other session was revoked by the reset

    me_this = client.get(reverse("me"))
    assert me_this.status_code == status.HTTP_200_OK  # But the confirming client stays logged in


@pytest.mark.django_db
def test_confirm_unknown_token_is_not_found(client, random_email, random_password):
    # An unrelated, unaffected user - a guessed/random token must not touch it
    other_email = random_email()
    other_password = random_password()
    register_user(APIClient(), other_email, other_password)

    response = client.post(reverse("password_reset_confirm", args=[uuid.uuid4()]), {"password": random_password()})
    assert response.status_code == status.HTTP_404_NOT_FOUND

    assert User.objects.get(email=other_email).check_password(other_password)  # Unrelated user's password is untouched


@pytest.mark.django_db
def test_confirm_expired_token_is_gone_and_password_unchanged(client, random_email, random_password):
    email = random_email()
    old_password = random_password()
    register_user(client, email, old_password)

    client.post(reverse("password_reset"), {"email": email})
    reset = PasswordResetToken.objects.get(user__email=email)
    expire_token(reset, settings.PASSWORD_RESET_TOKEN_TTL_MINUTES)

    response = client.post(reverse("password_reset_confirm", args=[reset.pk]), {"password": random_password()})
    assert response.status_code == status.HTTP_410_GONE

    assert not PasswordResetToken.objects.filter(pk=reset.pk).exists()  # Expired token is deleted, not just rejected
    assert User.objects.get(email=email).check_password(old_password)  # Password is untouched


@pytest.mark.django_db
def test_confirm_token_is_single_use(client, random_email, random_password):
    email = random_email()
    register_user(client, email, random_password())

    client.post(reverse("password_reset"), {"email": email})
    token = extract_confirm_token(mail.outbox[-1].body, "password/reset/confirm")

    first = client.post(reverse("password_reset_confirm", args=[token]), {"password": random_password()})
    assert first.status_code == status.HTTP_200_OK

    second = client.post(reverse("password_reset_confirm", args=[token]), {"password": random_password()})
    assert second.status_code == status.HTTP_404_NOT_FOUND  # The token was already deleted by the first confirm
