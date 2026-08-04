import pytest
from django.conf import settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from oauth.models import SocialAccount
from oauth.providers import GitHubProvider, GoogleProvider
from oauth.tests.conftest import LINK_PROVIDERS, complete_oauth_flow, random_uid
from users.tests.conftest import random_email, random_password, register_user


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LINK_PROVIDERS)
def test_linking_a_new_provider_to_the_current_account_succeeds(
    client, random_email, random_password, random_uid, provider_class, entry_url, callback_url
):
    register_user(client, random_email(), random_password())

    response = complete_oauth_flow(client, entry_url, callback_url, provider_class, random_uid(), random_email(), True)

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back into the app
    assert response.url == f"{settings.APP_URL}/account"

    accounts = client.get(reverse("social_account_list"))
    assert len(accounts.data) == 1
    assert accounts.data[0]["provider"] == provider_class.name


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LINK_PROVIDERS)
def test_linking_an_unverified_email_is_rejected_without_touching_the_database(
    client, random_email, random_password, random_uid, provider_class, entry_url, callback_url
):
    register_user(client, random_email(), random_password())

    response = complete_oauth_flow(client, entry_url, callback_url, provider_class, random_uid(), random_email(), False)

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back with an error, not a 4xx
    assert response.url == f"{settings.APP_URL}/account?error=unverified_email"
    assert not SocialAccount.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LINK_PROVIDERS)
def test_linking_a_second_time_is_fast_failed_by_the_view_before_reaching_the_provider(
    client, random_email, random_password, random_uid, provider_class, entry_url, callback_url
):
    register_user(client, random_email(), random_password())
    complete_oauth_flow(client, entry_url, callback_url, provider_class, random_uid(), random_email(), True)

    # No fetch_identity mock here on purpose - the view must redirect before
    # ever calling authorize_redirect, so there's nothing to mock against
    response = client.get(reverse(entry_url))

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back with an error, not a 4xx
    assert response.url == f"{settings.APP_URL}/account?error=provider_already_linked"


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LINK_PROVIDERS)
def test_linking_a_provider_account_already_owned_by_someone_else_is_rejected(
    client, random_email, random_password, random_uid, provider_class, entry_url, callback_url
):
    uid = random_uid()

    other_client = APIClient()
    register_user(other_client, random_email(), random_password())
    # The other user already links this exact provider account (uid)
    complete_oauth_flow(other_client, entry_url, callback_url, provider_class, uid, random_email(), True)

    register_user(client, random_email(), random_password())
    response = complete_oauth_flow(client, entry_url, callback_url, provider_class, uid, random_email(), True)

    assert response.status_code == status.HTTP_302_FOUND  # Redirected back with an error, not a 4xx
    assert response.url == f"{settings.APP_URL}/account?error=account_already_linked"

    # Still owned by the original user, not moved or duplicated
    assert SocialAccount.objects.filter(provider=provider_class.name, uid=uid).count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LINK_PROVIDERS)
def test_linking_requires_authentication(client, provider_class, entry_url, callback_url):
    response = client.get(reverse(entry_url))

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_listing_accounts_when_none_are_linked_is_empty(client, random_email, random_password):
    register_user(client, random_email(), random_password())

    response = client.get(reverse("social_account_list"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data == []


@pytest.mark.django_db
def test_listing_accounts_requires_authentication(client):
    response = client.get(reverse("social_account_list"))

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
@pytest.mark.parametrize("provider_class, entry_url, callback_url", LINK_PROVIDERS)
def test_unlinking_when_the_user_still_has_a_password_succeeds(
    client, random_email, random_password, random_uid, provider_class, entry_url, callback_url
):
    register_user(client, random_email(), random_password())  # Has a usable password
    complete_oauth_flow(client, entry_url, callback_url, provider_class, random_uid(), random_email(), True)

    response = client.delete(reverse("social_account_unlink", args=[provider_class.name]))

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert not SocialAccount.objects.filter(provider=provider_class.name).exists()


@pytest.mark.django_db
def test_unlinking_the_only_login_method_is_refused(client, random_email, random_uid):
    # Passwordless account (created via provider login, not registration) with
    # exactly one linked provider - unlinking it would leave no way to log in
    complete_oauth_flow(client, "google_login", "google_callback", GoogleProvider, random_uid(), random_email(), True)

    response = client.delete(reverse("social_account_unlink", args=["google"]))

    assert response.status_code == status.HTTP_409_CONFLICT
    assert SocialAccount.objects.filter(provider="google").exists()  # Nothing was removed


@pytest.mark.django_db
def test_unlinking_one_of_two_providers_succeeds(client, random_email, random_uid):
    complete_oauth_flow(client, "google_login", "google_callback", GoogleProvider, random_uid(), random_email(), True)
    complete_oauth_flow(client, "github_link", "github_callback", GitHubProvider, random_uid(), random_email(), True)

    response = client.delete(reverse("social_account_unlink", args=["google"]))

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert not SocialAccount.objects.filter(provider="google").exists()
    assert SocialAccount.objects.filter(provider="github").exists()  # The other one is untouched


@pytest.mark.django_db
def test_unlinking_a_provider_that_is_not_linked_is_not_found(client, random_email, random_password):
    register_user(client, random_email(), random_password())

    response = client.delete(reverse("social_account_unlink", args=["google"]))

    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_unlinking_requires_authentication(client):
    response = client.delete(reverse("social_account_unlink", args=["google"]))

    assert response.status_code == status.HTTP_403_FORBIDDEN
