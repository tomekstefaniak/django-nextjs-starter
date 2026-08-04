import uuid

import pytest
from django.conf import settings
from django.core import mail
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from users.models import AccountDeletionToken, PasswordResetToken, User
from users.tests.conftest import expire_token, extract_confirm_token, register_user


@pytest.mark.django_db
def test_delete_request_sends_confirmation_email(client, random_email, random_password):
    email = random_email()
    register_user(client, email, random_password())

    response = client.post(reverse("delete_account"))
    assert response.status_code == status.HTTP_200_OK

    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [email]
    assert AccountDeletionToken.objects.filter(user__email=email).exists()


@pytest.mark.django_db
def test_delete_request_without_a_session_is_rejected(client):
    response = client.post(reverse("delete_account"))
    assert response.status_code == status.HTTP_403_FORBIDDEN

    assert not AccountDeletionToken.objects.exists()


@pytest.mark.django_db
def test_confirm_deletes_the_user_and_clears_the_session(client, random_email, random_password):
    email = random_email()
    register_user(client, email, random_password())

    client.post(reverse("delete_account"))
    token = extract_confirm_token(mail.outbox[-1].body, "delete/confirm")
    mail.outbox.clear()  # Drop the confirmation link email, so the outbox below holds only the notification

    response = client.post(reverse("confirm_delete_account", args=[token]))
    assert response.status_code == status.HTTP_200_OK

    assert not User.objects.filter(email=email).exists()  # The user row itself is gone

    me = client.get(reverse("me"))
    assert me.status_code == status.HTTP_403_FORBIDDEN  # The session no longer resolves to a user

    assert len(mail.outbox) == 1  # The (now-deleted) owner is notified their account is gone
    assert mail.outbox[0].to == [email]


@pytest.mark.django_db
def test_confirm_cascades_to_the_users_other_tokens(client, random_email, random_password):
    email = random_email()
    register_user(client, email, random_password())
    user = User.objects.get(email=email)

    # An unrelated token this same user happened to have outstanding
    reset = PasswordResetToken.objects.create(user=user)

    client.post(reverse("delete_account"))
    token = extract_confirm_token(mail.outbox[-1].body, "delete/confirm")
    client.post(reverse("confirm_delete_account", args=[token]))

    assert not PasswordResetToken.objects.filter(pk=reset.pk).exists()  # Cascaded from the deleted user


@pytest.mark.django_db
def test_confirm_unknown_token_is_not_found(client, random_email, random_password):
    # An unrelated, existing user - a guessed/random token must not delete them
    other_email = random_email()
    register_user(APIClient(), other_email, random_password())

    response = client.post(reverse("confirm_delete_account", args=[uuid.uuid4()]))
    assert response.status_code == status.HTTP_404_NOT_FOUND

    assert User.objects.filter(email=other_email).exists()  # Unrelated user is untouched


@pytest.mark.django_db
def test_confirm_expired_token_is_gone_and_user_survives(client, random_email, random_password):
    email = random_email()
    register_user(client, email, random_password())

    client.post(reverse("delete_account"))
    deletion = AccountDeletionToken.objects.get(user__email=email)
    expire_token(deletion, settings.ACCOUNT_DELETION_TOKEN_TTL_MINUTES)

    response = client.post(reverse("confirm_delete_account", args=[deletion.pk]))
    assert response.status_code == status.HTTP_410_GONE

    assert not AccountDeletionToken.objects.filter(pk=deletion.pk).exists()  # Expired token is deleted, not just rejected
    assert User.objects.filter(email=email).exists()  # The account was never actually deleted


@pytest.mark.django_db
def test_confirm_token_is_single_use(client, random_email, random_password):
    email = random_email()
    register_user(client, email, random_password())

    client.post(reverse("delete_account"))
    token = extract_confirm_token(mail.outbox[-1].body, "delete/confirm")

    first = client.post(reverse("confirm_delete_account", args=[token]))
    assert first.status_code == status.HTTP_200_OK

    second = client.post(reverse("confirm_delete_account", args=[token]))
    assert second.status_code == status.HTTP_404_NOT_FOUND  # The token and the user are both already gone
