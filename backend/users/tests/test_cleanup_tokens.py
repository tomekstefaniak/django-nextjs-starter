import pytest
from django.conf import settings
from django.core.management import call_command

from users.models import (
    AccountDeletionToken,
    EmailChangeToken,
    EmailVerificationToken,
    PasswordResetToken,
    User,
)
from users.tests.conftest import expire_token


# Each test creates one fresh and one expired token of a single type, runs the
# command, and asserts only the expired one is gone. Checking the fresh one
# survives matters as much as the expired one being deleted - without it the
# test would still pass if the command wrongly deleted everything.


@pytest.mark.django_db
def test_cleanup_deletes_only_expired_email_verification_tokens():
    fresh = EmailVerificationToken.objects.create(email="fresh@example.com", password="h")
    expired = EmailVerificationToken.objects.create(email="expired@example.com", password="h")
    expire_token(expired, settings.EMAIL_VERIFICATION_TOKEN_TTL_MINUTES)

    call_command("cleanup_tokens")

    assert EmailVerificationToken.objects.filter(pk=fresh.pk).exists()
    assert not EmailVerificationToken.objects.filter(pk=expired.pk).exists()


@pytest.mark.django_db
def test_cleanup_deletes_only_expired_email_change_tokens():
    user = User.objects.create_user(email="user@example.com", password="Str0ng!Pass")
    fresh = EmailChangeToken.objects.create(user=user, new_email="fresh@example.com")
    expired = EmailChangeToken.objects.create(user=user, new_email="expired@example.com")
    expire_token(expired, settings.EMAIL_CHANGE_TOKEN_TTL_MINUTES)

    call_command("cleanup_tokens")

    assert EmailChangeToken.objects.filter(pk=fresh.pk).exists()
    assert not EmailChangeToken.objects.filter(pk=expired.pk).exists()


@pytest.mark.django_db
def test_cleanup_deletes_only_expired_password_reset_tokens():
    user = User.objects.create_user(email="user@example.com", password="Str0ng!Pass")
    fresh = PasswordResetToken.objects.create(user=user)
    expired = PasswordResetToken.objects.create(user=user)
    expire_token(expired, settings.PASSWORD_RESET_TOKEN_TTL_MINUTES)

    call_command("cleanup_tokens")

    assert PasswordResetToken.objects.filter(pk=fresh.pk).exists()
    assert not PasswordResetToken.objects.filter(pk=expired.pk).exists()


@pytest.mark.django_db
def test_cleanup_deletes_only_expired_account_deletion_tokens():
    user = User.objects.create_user(email="user@example.com", password="Str0ng!Pass")
    fresh = AccountDeletionToken.objects.create(user=user)
    expired = AccountDeletionToken.objects.create(user=user)
    expire_token(expired, settings.ACCOUNT_DELETION_TOKEN_TTL_MINUTES)

    call_command("cleanup_tokens")

    assert AccountDeletionToken.objects.filter(pk=fresh.pk).exists()
    assert not AccountDeletionToken.objects.filter(pk=expired.pk).exists()


@pytest.mark.django_db
def test_cleanup_on_an_empty_database_is_a_noop():
    # The command iterates every token model unconditionally, so it must not
    # error when there's nothing to delete (e.g. a nightly cron on a quiet day)
    call_command("cleanup_tokens")

    assert not EmailVerificationToken.objects.exists()
    assert not EmailChangeToken.objects.exists()
    assert not PasswordResetToken.objects.exists()
    assert not AccountDeletionToken.objects.exists()
