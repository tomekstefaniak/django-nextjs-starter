import uuid

import pytest
from django.conf import settings
from django.core import mail
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from users.models import EmailVerificationToken, User
from users.tests.conftest import expire_token, extract_confirm_token, register_user


@pytest.mark.django_db
def test_register_then_confirm_creates_user_and_logs_in(client, random_email, random_password):
    register_user(client, random_email(), random_password())


@pytest.mark.django_db
def test_register_stores_password_as_hash_not_plaintext(client, random_email, random_password):
    email = random_email()
    password = random_password()
    register_user(client, email, password)

    user = User.objects.get(email=email)
    assert user.password != password  # Stored password is never the plaintext
    assert user.check_password(password)  # But the stored hash still verifies against the original password


@pytest.mark.django_db
def test_register_invalid_email_is_rejected(client, random_password):
    response = client.post(reverse("register"), {
        "email": "not-an-email",
        "password": random_password(),
    })
    assert response.status_code == status.HTTP_400_BAD_REQUEST

    assert len(mail.outbox) == 0  # No confirmation email was sent
    assert not EmailVerificationToken.objects.exists()  # No verification token was created


@pytest.mark.django_db
@pytest.mark.parametrize("password", [
    "Sh0rt!",  # Too short
    "nouppercase1!",  # No uppercase letter
    "NoDigitsHere!",  # No digit
    "NoSpecialChar123",  # No special character
])
def test_register_weak_password_is_rejected(client, random_email, password):
    response = client.post(reverse("register"), {
        "email": random_email(),
        "password": password,
    })
    assert response.status_code == status.HTTP_400_BAD_REQUEST

    assert len(mail.outbox) == 0  # No confirmation email was sent
    assert not EmailVerificationToken.objects.exists()  # No verification token was created


@pytest.mark.django_db
def test_register_taken_email_silently_no_ops(client, random_email, random_password):
    email = random_email()
    register_user(client, email, random_password())

    response = client.post(reverse("register"), {
        "email": email,
        "password": random_password(),
    })
    assert response.status_code == status.HTTP_200_OK  # Response is the same 200 as a fresh registration

    assert len(mail.outbox) == 0  # No second confirmation email was sent for the taken address
    assert not EmailVerificationToken.objects.filter(email=email).exists()  # No new verification token was created


@pytest.mark.django_db
def test_confirm_unknown_token_is_not_found(client, random_email, random_password):
    # An unrelated, already-registered user - a guessed/random token must not affect them
    other_email = random_email()
    register_user(APIClient(), other_email, random_password())
    user_count_before = User.objects.count()

    response = client.post(reverse("confirm_registration", args=[uuid.uuid4()]))
    assert response.status_code == status.HTTP_404_NOT_FOUND

    assert User.objects.count() == user_count_before  # No user was created or removed
    assert User.objects.filter(email=other_email).exists()  # Unrelated user is untouched


@pytest.mark.django_db
def test_confirm_expired_token_is_gone_and_deleted(client, random_email, random_password):
    email = random_email()
    client.post(reverse("register"), {"email": email, "password": random_password()})

    verification = EmailVerificationToken.objects.get(email=email)
    expire_token(verification, settings.EMAIL_VERIFICATION_TOKEN_TTL_MINUTES)

    response = client.post(reverse("confirm_registration", args=[verification.pk]))
    assert response.status_code == status.HTTP_410_GONE

    assert not EmailVerificationToken.objects.filter(pk=verification.pk).exists()  # Expired token is deleted, not just rejected
    assert not User.objects.filter(email=email).exists()  # No user was created from the expired token


@pytest.mark.django_db
def test_confirm_token_is_single_use(client, random_email, random_password):
    email = random_email()
    password = random_password()
    client.post(reverse("register"), {"email": email, "password": password})

    token = extract_confirm_token(mail.outbox[0].body, "register/confirm")

    first = client.post(reverse("confirm_registration", args=[token]))
    assert first.status_code == status.HTTP_201_CREATED

    second = client.post(reverse("confirm_registration", args=[token]))
    assert second.status_code == status.HTTP_404_NOT_FOUND  # The token was already deleted by the first confirm


@pytest.mark.django_db
def test_confirm_when_email_taken_in_the_meantime_conflicts(client, random_email, random_password):
    email = random_email()
    client.post(reverse("register"), {"email": email, "password": random_password()})
    verification = EmailVerificationToken.objects.get(email=email)

    # Someone else registers and confirms the same email address while the
    # first verification token is still outstanding
    other_client_password = random_password()
    other_client = APIClient()
    other_client.post(reverse("register"), {"email": email, "password": other_client_password})
    other_token = extract_confirm_token(mail.outbox[-1].body, "register/confirm")
    confirmed = other_client.post(reverse("confirm_registration", args=[other_token]))
    assert confirmed.status_code == status.HTTP_201_CREATED

    existing_user = User.objects.get(email=email)

    response = client.post(reverse("confirm_registration", args=[verification.pk]))
    assert response.status_code == status.HTTP_409_CONFLICT

    assert not EmailVerificationToken.objects.filter(pk=verification.pk).exists()  # Stale token is cleaned up
    assert User.objects.get(email=email).pk == existing_user.pk  # The other client's account is untouched
