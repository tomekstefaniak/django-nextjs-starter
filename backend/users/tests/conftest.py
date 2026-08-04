import re
import uuid
from datetime import timedelta

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone
from rest_framework import status


UUID_RE = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"


def extract_confirm_token(email_body, path_prefix):
    """Pull the token out of a confirmation link of the form
    <APP_URL>/<path_prefix>/<uuid>/ - every email-confirmation flow
    (registration, password reset, email change, account deletion) sends
    exactly this shape, differing only in path_prefix."""
    match = re.search(rf"{re.escape(path_prefix)}/({UUID_RE})/", email_body)
    assert match, f"no confirmation link found in email body: {email_body!r}"
    return match.group(1)


def expire_token(token, ttl_minutes):
    """Backdate a token's created_at past its TTL, so is_expired() reports it
    as expired - every token model's TTL check is created_at + ttl_minutes."""
    type(token).objects.filter(pk=token.pk).update(
        created_at=timezone.now() - timedelta(minutes=ttl_minutes + 1)
    )


def register_user(client, email, password):
    """Arrange step for any test that needs a logged-in user - registers
    and confirms via the real endpoints, leaving `client` authenticated."""
    response = client.post(reverse("register"), {
        "email": email,
        "password": password,
    })
    assert response.status_code == status.HTTP_200_OK

    assert len(mail.outbox) == 1
    sent = mail.outbox[0]
    assert sent.to == [email]

    token = extract_confirm_token(sent.body, "register/confirm")
    mail.outbox.clear()  # This helper owns sending it, so it owns clearing it too

    response = client.post(reverse("confirm_registration", args=[token]))
    assert response.status_code == status.HTTP_201_CREATED

    # session should be logged in as the new user now
    me = client.get(reverse("me"))
    assert me.status_code == status.HTTP_200_OK
    assert me.data["email"] == email


@pytest.fixture
def random_email():
    """A unique, valid email each call - avoids collisions between tests
    on the unique email constraint and hardcoded fixture addresses."""
    def make(domain="example.com"):
        return f"user-{uuid.uuid4().hex}@{domain}"
    return make


@pytest.fixture
def random_password():
    """A password that satisfies AUTH_PASSWORD_VALIDATORS (length, digit,
    uppercase, special char - see users.validators.CustomPasswordValidator),
    with a random component so tests aren't relying on one hardcoded value."""
    def make():
        return f"Str0ng!Pass-{uuid.uuid4().hex[:8]}"
    return make
