from unittest.mock import patch

import pytest
from authlib.integrations.base_client import OAuthError
from django.conf import settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from oauth.models import SocialAccount
from oauth.tests.conftest import LOGIN_PROVIDERS, complete_oauth_flow, random_uid
from users.models import User
from users.tests.conftest import random_email, random_password, register_user


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LOGIN_PROVIDERS)
def test_new_identity_registers_a_passwordless_account_and_logs_in(
    client, random_email, random_uid, provider_class, entry_url, callback_url
):
    email = random_email()
    uid = random_uid()

    response = complete_oauth_flow(client, entry_url, callback_url, provider_class, uid, email, True)

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back into the app
    assert response.url == f"{settings.APP_URL}/"

    user = User.objects.get(email=email)
    assert not user.has_usable_password()  # Provider-only account, no password was ever set
    assert SocialAccount.objects.filter(user=user, provider=provider_class.name, uid=uid).exists()

    me = client.get(reverse("me"))
    assert me.status_code == status.HTTP_200_OK  # The session is authenticated
    assert me.data["email"] == email


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LOGIN_PROVIDERS)
def test_existing_linked_identity_logs_straight_in(
    client, random_email, random_uid, provider_class, entry_url, callback_url
):
    email = random_email()
    uid = random_uid()

    # First visit creates the account and the link
    complete_oauth_flow(client, entry_url, callback_url, provider_class, uid, email, True)
    user = User.objects.get(email=email)
    assert SocialAccount.objects.filter(provider=provider_class.name, uid=uid).count() == 1

    other_client = APIClient()
    response = complete_oauth_flow(other_client, entry_url, callback_url, provider_class, uid, email, True)

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back into the app
    assert response.url == f"{settings.APP_URL}/"

    # No new User or SocialAccount was created - same uid logs into the same user
    assert User.objects.filter(email=email).count() == 1
    assert SocialAccount.objects.filter(provider=provider_class.name, uid=uid).count() == 1

    me = other_client.get(reverse("me"))
    assert me.data["email"] == email  # Same account - the unique email constraint rules out a second one


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LOGIN_PROVIDERS)
def test_existing_linked_identity_relabels_a_changed_email(
    client, random_email, random_uid, provider_class, entry_url, callback_url
):
    uid = random_uid()
    original_email = random_email()
    complete_oauth_flow(client, entry_url, callback_url, provider_class, uid, original_email, True)

    new_email = random_email()
    other_client = APIClient()
    complete_oauth_flow(other_client, entry_url, callback_url, provider_class, uid, new_email, True)

    # The user's own email is untouched - it's the SocialAccount's label that's refreshed
    social = SocialAccount.objects.get(provider=provider_class.name, uid=uid)
    assert social.email == new_email
    assert User.objects.get(pk=social.user_id).email == original_email


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LOGIN_PROVIDERS)
def test_verified_email_matching_a_password_account_auto_links(
    client, random_email, random_password, random_uid, provider_class, entry_url, callback_url
):
    email = random_email()
    uid = random_uid()
    register_user(APIClient(), email, random_password())  # A normal password account exists

    response = complete_oauth_flow(client, entry_url, callback_url, provider_class, uid, email, True)

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back into the app
    assert response.url == f"{settings.APP_URL}/"

    user = User.objects.get(email=email)
    assert user.has_usable_password()  # The original password account, not a new one
    assert SocialAccount.objects.filter(user=user, provider=provider_class.name, uid=uid).exists()

    me = client.get(reverse("me"))
    assert me.data["email"] == email  # Logged in as the pre-existing account


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LOGIN_PROVIDERS)
def test_unverified_email_is_rejected_without_touching_the_database(
    client, random_email, random_uid, provider_class, entry_url, callback_url
):
    email = random_email()

    response = complete_oauth_flow(client, entry_url, callback_url, provider_class, random_uid(), email, False)

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back with an error, not a 4xx
    assert response.url == f"{settings.APP_URL}/login?error=unverified_email"

    assert not User.objects.filter(email=email).exists()  # No account was created
    assert not SocialAccount.objects.exists()  # No link was created


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LOGIN_PROVIDERS)
def test_email_matching_an_account_with_a_different_link_of_the_same_provider_is_rejected(
    client, random_email, random_uid, provider_class, entry_url, callback_url
):
    email = random_email()
    original_uid = random_uid()
    # This user already has *a* provider account linked (different uid, same provider)
    complete_oauth_flow(client, entry_url, callback_url, provider_class, original_uid, email, True)

    # A second, different provider account happens to report the same email
    other_uid = random_uid()
    other_client = APIClient()
    response = complete_oauth_flow(other_client, entry_url, callback_url, provider_class, other_uid, email, True)

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back with an error, not a 4xx
    assert response.url == f"{settings.APP_URL}/login?error=provider_collision"

    # Neither the existing link nor a new one for other_uid was created
    assert SocialAccount.objects.filter(provider=provider_class.name, uid=original_uid).exists()
    assert not SocialAccount.objects.filter(provider=provider_class.name, uid=other_uid).exists()


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LOGIN_PROVIDERS)
def test_provider_cancellation_redirects_without_touching_the_database(
    client, random_email, provider_class, entry_url, callback_url
):
    client.get(reverse(entry_url))
    with patch.object(provider_class, "fetch_identity", side_effect=OAuthError("access_denied")):
        response = client.get(reverse(callback_url))

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back with an error, not a 4xx
    assert response.url == f"{settings.APP_URL}/login?error=oauth_cancelled"
    assert not User.objects.exists()  # Nothing was created


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LOGIN_PROVIDERS)
def test_unexpected_provider_error_redirects_without_touching_the_database(
    client, random_email, provider_class, entry_url, callback_url
):
    client.get(reverse(entry_url))
    with patch.object(provider_class, "fetch_identity", side_effect=Exception("boom")):
        response = client.get(reverse(callback_url))

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back with an error, not a 4xx
    assert response.url == f"{settings.APP_URL}/login?error=oauth_failed"
    assert not User.objects.exists()  # Nothing was created
