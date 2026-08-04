import uuid

import pytest
from django.conf import settings
from django.core import mail
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from users.models import EmailChangeToken, User
from users.tests.conftest import expire_token, extract_confirm_token, register_user


@pytest.mark.django_db
def test_change_request_sends_confirmation_email_to_the_new_address(client, random_email, random_password):
    old_email = random_email()
    new_email = random_email()
    password = random_password()
    register_user(client, old_email, password)

    response = client.post(reverse("change_email"), {
        "new_email": new_email,
        "password": password,
    })
    assert response.status_code == status.HTTP_200_OK

    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [new_email]  # Confirmation goes to the new address, not the old one
    assert EmailChangeToken.objects.filter(user__email=old_email, new_email=new_email).exists()
    assert User.objects.get(pk__in=User.objects.filter(email=old_email)).email == old_email  # Not changed yet


@pytest.mark.django_db
def test_change_request_with_wrong_password_is_rejected(client, random_email, random_password):
    old_email = random_email()
    register_user(client, old_email, random_password())

    response = client.post(reverse("change_email"), {
        "new_email": random_email(),
        "password": "definitely-the-wrong-password",
    })
    assert response.status_code == status.HTTP_403_FORBIDDEN

    assert not EmailChangeToken.objects.exists()


@pytest.mark.django_db
def test_change_request_to_a_taken_email_silently_no_ops(client, random_email, random_password):
    taken_email = random_email()
    register_user(APIClient(), taken_email, random_password())  # Someone else already has this address

    password = random_password()
    register_user(client, random_email(), password)

    response = client.post(reverse("change_email"), {
        "new_email": taken_email,
        "password": password,
    })
    assert response.status_code == status.HTTP_200_OK  # Same 200 as a free email

    assert len(mail.outbox) == 0  # No confirmation email was sent for the taken address
    assert not EmailChangeToken.objects.filter(new_email=taken_email).exists()


@pytest.mark.django_db
def test_change_request_without_a_session_is_rejected(client, random_email, random_password):
    response = client.post(reverse("change_email"), {
        "new_email": random_email(),
        "password": random_password(),
    })
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_confirm_updates_the_users_email(client, random_email, random_password):
    old_email = random_email()
    new_email = random_email()
    password = random_password()
    register_user(client, old_email, password)

    client.post(reverse("change_email"), {"new_email": new_email, "password": password})
    token = extract_confirm_token(mail.outbox[-1].body, "email/change/confirm")
    mail.outbox.clear()  # Drop the confirmation link email, so the outbox below holds only the alert

    response = client.post(reverse("confirm_change_email", args=[token]))
    assert response.status_code == status.HTTP_200_OK

    assert User.objects.filter(email=new_email).exists()  # The new address is now in use
    assert not User.objects.filter(email=old_email).exists()  # The old address is gone

    assert len(mail.outbox) == 1  # The previous address is alerted, so a hijack is noticed by its real owner
    assert mail.outbox[0].to == [old_email]


@pytest.mark.django_db
def test_confirm_when_new_email_taken_in_the_meantime_conflicts(client, random_email, random_password):
    old_email = random_email()
    new_email = random_email()
    password = random_password()
    register_user(client, old_email, password)

    client.post(reverse("change_email"), {"new_email": new_email, "password": password})
    change = EmailChangeToken.objects.get(user__email=old_email)
    mail.outbox.clear()  # Drop the change-email confirmation sent above

    # Someone else registers and confirms the same address while the change token is outstanding
    register_user(APIClient(), new_email, random_password())

    response = client.post(reverse("confirm_change_email", args=[change.pk]))
    assert response.status_code == status.HTTP_409_CONFLICT

    assert not EmailChangeToken.objects.filter(pk=change.pk).exists()  # Stale token is cleaned up
    assert User.objects.get(email=old_email).pk is not None  # The original account still has its old email


@pytest.mark.django_db
def test_confirm_unknown_token_is_not_found(client, random_email, random_password):
    # An unrelated, existing user - a guessed/random token must not touch their email
    other_email = random_email()
    register_user(APIClient(), other_email, random_password())

    response = client.post(reverse("confirm_change_email", args=[uuid.uuid4()]))
    assert response.status_code == status.HTTP_404_NOT_FOUND

    assert User.objects.filter(email=other_email).exists()  # Unrelated user's email is untouched


@pytest.mark.django_db
def test_confirm_expired_token_is_gone_and_email_unchanged(client, random_email, random_password):
    old_email = random_email()
    new_email = random_email()
    password = random_password()
    register_user(client, old_email, password)

    client.post(reverse("change_email"), {"new_email": new_email, "password": password})
    change = EmailChangeToken.objects.get(user__email=old_email)
    expire_token(change, settings.EMAIL_CHANGE_TOKEN_TTL_MINUTES)

    response = client.post(reverse("confirm_change_email", args=[change.pk]))
    assert response.status_code == status.HTTP_410_GONE

    assert not EmailChangeToken.objects.filter(pk=change.pk).exists()  # Expired token is deleted, not just rejected
    assert User.objects.get(email=old_email)  # The email was never actually changed


@pytest.mark.django_db
def test_confirm_token_is_single_use(client, random_email, random_password):
    old_email = random_email()
    password = random_password()
    register_user(client, old_email, password)

    client.post(reverse("change_email"), {"new_email": random_email(), "password": password})
    token = extract_confirm_token(mail.outbox[-1].body, "email/change/confirm")

    first = client.post(reverse("confirm_change_email", args=[token]))
    assert first.status_code == status.HTTP_200_OK

    second = client.post(reverse("confirm_change_email", args=[token]))
    assert second.status_code == status.HTTP_404_NOT_FOUND  # The token was already deleted by the first confirm
