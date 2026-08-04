import pytest
from django.conf import settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from oauth.models import SocialAccount
from oauth.providers import GitHubProvider, GoogleProvider
from oauth.services import ProviderAlreadyLinkedError, link_social_account
from oauth.tests.conftest import LINK_PROVIDERS, LOGIN_PROVIDERS, PROVIDER_FLOWS, complete_oauth_flow, random_uid
from users.models import User
from users.tests.conftest import random_email, random_password, register_user


@pytest.mark.django_db
@pytest.mark.parametrize("provider", PROVIDER_FLOWS)
def test_login_via_a_new_provider_account_matching_an_account_that_already_links_this_provider_is_a_collision(
    client, random_email, random_password, random_uid, provider
):
    # Register an account on email x
    email_x = random_email()
    register_user(client, email_x, random_password())

    # Link a social account (uid_1) that reports a different email, y - the
    # logged-in client links it onto the email-x account, so the emails diverge
    email_y = random_email()
    uid_1 = random_uid()
    complete_oauth_flow(client, provider.link_url, provider.callback_url, provider.provider_class, uid_1, email_y, True)
    user = User.objects.get(email=email_x)
    assert SocialAccount.objects.get(provider=provider.provider_class.name, uid=uid_1).email == email_y

    # Log in through a different, never-before-seen social account (uid_2) of
    # the same provider, which reports the original email, x
    uid_2 = random_uid()
    other_client = APIClient()
    response = complete_oauth_flow(
        other_client, provider.login_url, provider.callback_url, provider.provider_class, uid_2, email_x, True
    )

    # Can't register a second account (email x is taken) and can't auto-link uid_2
    # onto that account either (it already has a different account of this provider,
    # uid_1) - so it's refused as a collision, not silently split into a new account
    assert response.status_code == status.HTTP_302_FOUND  # Redirected back with an error, not a 4xx
    assert response.url == f"{settings.APP_URL}/login?error=provider_collision"

    assert User.objects.filter(email=email_x).count() == 1  # No second account was created
    assert not SocialAccount.objects.filter(uid=uid_2).exists()  # uid_2 was not linked anywhere
    assert SocialAccount.objects.filter(user=user, provider=provider.provider_class.name).count() == 1  # Still just uid_1


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LOGIN_PROVIDERS)
def test_auto_link_matches_an_existing_account_case_insensitively(
    client, random_password, random_uid, provider_class, entry_url, callback_url
):
    email = f"user-{random_uid()}@example.com"
    register_user(client, email, random_password())

    # The provider reports the same address with different casing
    other_client = APIClient()
    response = complete_oauth_flow(
        other_client, entry_url, callback_url, provider_class, random_uid(), email.upper(), True
    )

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back into the app
    assert response.url == f"{settings.APP_URL}/"

    # Auto-linked to the existing account, not a second one created for the differently-cased address
    assert User.objects.filter(email__iexact=email).count() == 1
    user = User.objects.get(email__iexact=email)
    assert user.has_usable_password()  # The original password account


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LOGIN_PROVIDERS)
def test_unverified_email_is_rejected_even_for_an_already_linked_account(
    client, random_email, random_uid, provider_class, entry_url, callback_url
):
    uid = random_uid()
    email = random_email()
    complete_oauth_flow(client, entry_url, callback_url, provider_class, uid, email, True)

    # Same uid, already linked - but this particular round-trip reports unverified,
    # which must still block the login rather than falling through to the known-social path
    other_client = APIClient()
    response = complete_oauth_flow(other_client, entry_url, callback_url, provider_class, uid, email, False)

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back with an error, not a 4xx
    assert response.url == f"{settings.APP_URL}/login?error=unverified_email"

    me = other_client.get(reverse("me"))
    assert me.status_code == status.HTTP_403_FORBIDDEN  # Not logged in


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LOGIN_PROVIDERS)
def test_known_uid_login_does_not_leak_into_unrelated_password_account_with_same_email(
    client, random_email, random_password, random_uid, provider_class, entry_url, callback_url
):
    # Account B: plain password account, no social link at all
    colliding_email = random_email()
    other_client = APIClient()
    register_user(other_client, colliding_email, random_password())

    # Account A: establishes the known uid on a different email
    uid = random_uid()
    original_email = random_email()
    complete_oauth_flow(client, entry_url, callback_url, provider_class, uid, original_email, True)
    user_a = User.objects.get(email=original_email)

    # Same uid logs in again, but the provider now reports B's email
    third_client = APIClient()
    response = complete_oauth_flow(third_client, entry_url, callback_url, provider_class, uid, colliding_email, True)

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back into the app
    assert response.url == f"{settings.APP_URL}/"

    me = third_client.get(reverse("me"))
    assert me.data["email"] == original_email  # Resolved by uid - logged into A, not B

    assert User.objects.get(pk=user_a.pk).email == original_email  # A's own email untouched
    assert SocialAccount.objects.get(provider=provider_class.name, uid=uid).email == colliding_email  # Only the label relabeled

    assert not User.objects.get(email=colliding_email).social_accounts.exists()  # B still has no social link
    me_b = other_client.get(reverse("me"))
    assert me_b.data["email"] == colliding_email  # B's own session is still B, untouched


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LOGIN_PROVIDERS)
def test_known_uid_login_does_not_leak_into_unrelated_account_that_is_itself_social_linked(
    client, random_email, random_uid, provider_class, entry_url, callback_url
):
    # Account B: created and linked via its own, unrelated oauth identity
    other_uid = random_uid()
    colliding_email = random_email()
    other_client = APIClient()
    complete_oauth_flow(other_client, entry_url, callback_url, provider_class, other_uid, colliding_email, True)

    # Account A: establishes the known uid on a different email
    uid = random_uid()
    original_email = random_email()
    complete_oauth_flow(client, entry_url, callback_url, provider_class, uid, original_email, True)
    user_a = User.objects.get(email=original_email)

    # Same uid logs in again, but the provider now reports B's email
    third_client = APIClient()
    response = complete_oauth_flow(third_client, entry_url, callback_url, provider_class, uid, colliding_email, True)

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back into the app
    assert response.url == f"{settings.APP_URL}/"

    me = third_client.get(reverse("me"))
    assert me.data["email"] == original_email  # Resolved by uid - logged into A, not B
    assert User.objects.get(pk=user_a.pk).email == original_email  # A's own email untouched

    # B's own link is untouched - still points at B
    assert SocialAccount.objects.get(provider=provider_class.name, uid=other_uid).user.email == colliding_email


@pytest.mark.django_db
def test_auto_link_succeeds_when_a_different_provider_is_already_linked(
    client, random_email, random_password, random_uid
):
    email = random_email()
    register_user(client, email, random_password())
    # Already logs in with Google
    complete_oauth_flow(client, "google_link", "google_callback", GoogleProvider, random_uid(), email, True)

    # GitHub, a different provider, reports a verified email matching the same account
    other_client = APIClient()
    response = complete_oauth_flow(other_client, "github_login", "github_callback", GitHubProvider, random_uid(), email, True)

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back into the app
    assert response.url == f"{settings.APP_URL}/"

    user = User.objects.get(email=email)
    assert SocialAccount.objects.filter(user=user, provider="google").exists()  # Original link untouched
    assert SocialAccount.objects.filter(user=user, provider="github").exists()  # New provider auto-linked


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LINK_PROVIDERS)
def test_linking_ignores_email_collision_with_unrelated_user(
    client, random_email, random_password, random_uid, provider_class, entry_url, callback_url
):
    register_user(client, random_email(), random_password())

    # Unrelated account Y, owns the email the provider is about to report
    colliding_email = random_email()
    other_client = APIClient()
    register_user(other_client, colliding_email, random_password())

    response = complete_oauth_flow(client, entry_url, callback_url, provider_class, random_uid(), colliding_email, True)

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back into the app
    assert response.url == f"{settings.APP_URL}/account"

    # Linked despite the email coincidence - link is scoped by uid, not email
    assert SocialAccount.objects.filter(provider=provider_class.name, email=colliding_email).exists()

    assert not User.objects.get(email=colliding_email).social_accounts.exists()  # Y still has no social link
    me_y = other_client.get(reverse("me"))
    assert me_y.data["email"] == colliding_email  # Y's own session is still Y, untouched


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class", [GoogleProvider, GitHubProvider], ids=["google", "github"])
def test_link_service_rejects_second_link_even_bypassing_view_fast_fail(
    client, random_email, random_password, random_uid, provider_class
):
    email = random_email()
    register_user(client, email, random_password())
    user = User.objects.get(email=email)

    link_social_account(user, provider_class.name, random_uid(), random_email(), True)

    # Calling the service directly, as if a second tab raced past the view's own fast-fail check
    with pytest.raises(ProviderAlreadyLinkedError):
        link_social_account(user, provider_class.name, random_uid(), random_email(), True)

    assert SocialAccount.objects.filter(user=user, provider=provider_class.name).count() == 1  # Still just the first link
