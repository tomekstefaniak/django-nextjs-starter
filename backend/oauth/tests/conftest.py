import uuid
from dataclasses import dataclass
from unittest.mock import patch

import pytest
from django.urls import reverse

from oauth.providers import GitHubProvider, GoogleProvider

# Shared across every oauth test file that needs to run the same scenario for
# both providers - BaseLoginView/BaseLinkView/BaseCallbackView are provider-agnostic,
# so the flow tests only vary by which provider_class/urls they exercise
LOGIN_PROVIDERS = [
    pytest.param(GoogleProvider, "google_login", "google_callback", id="google"),
    pytest.param(GitHubProvider, "github_login", "github_callback", id="github"),
]

# Same shape as LOGIN_PROVIDERS but for the link flow (BaseLinkView entry point
# instead of BaseLoginView) - kept separate since login and link tests each
# only need one of the two entry points, not both
LINK_PROVIDERS = [
    pytest.param(GoogleProvider, "google_link", "google_callback", id="google"),
    pytest.param(GitHubProvider, "github_link", "github_callback", id="github"),
]


@dataclass
class ProviderFlow:
    """Bundles every url a provider has, for tests that need more than one entry point at once."""

    provider_class: type
    login_url: str
    link_url: str
    callback_url: str


# One bundled entry per provider - for tests that need both the login and the
# link entry point in the same test, so the link/callback urls don't need to
# be re-derived (pytest requires a test to accept every name a parametrize
# call declares, even ones a given test has no use for, so a single object is
# what makes "take only the field you need" possible)
PROVIDER_FLOWS = [
    pytest.param(ProviderFlow(GoogleProvider, "google_login", "google_link", "google_callback"), id="google"),
    pytest.param(ProviderFlow(GitHubProvider, "github_login", "github_link", "github_callback"), id="github"),
]


def complete_oauth_flow(client, entry_url, callback_url, provider_class, uid, email, verified):
    """Visit entry_url first (login/ or link/) so oauth_intent is set the way
    a real flow sets it, then hit callback_url with fetch_identity mocked -
    the only network call anywhere in the flow, and the boundary every oauth
    test mocks at."""
    client.get(reverse(entry_url))
    with patch.object(provider_class, "fetch_identity", return_value=(uid, email, verified)):
        return client.get(reverse(callback_url))


@pytest.fixture
def random_uid():
    """A unique provider-side account id each call - avoids collisions on
    uq_provider_uid between tests, and between calls within the same test
    that need two distinct provider accounts."""
    def make():
        return f"uid-{uuid.uuid4().hex}"
    return make
