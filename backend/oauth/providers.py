from authlib.integrations.django_client import OAuth
from django.conf import settings

from oauth.models import SocialAccount


_oauth = OAuth()
_oauth.register(
    name="google",
    client_id=settings.GOOGLE_OAUTH_CLIENT_ID,
    client_secret=settings.GOOGLE_OAUTH_CLIENT_SECRET,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)
_oauth.register(
    name="github",
    client_id=settings.GITHUB_OAUTH_CLIENT_ID,
    client_secret=settings.GITHUB_OAUTH_CLIENT_SECRET,
    access_token_url="https://github.com/login/oauth/access_token",
    authorize_url="https://github.com/login/oauth/authorize",
    api_base_url="https://api.github.com/",
    client_kwargs={"scope": "read:user user:email"},
)


class GoogleProvider:
    name = SocialAccount.Provider.GOOGLE

    def authorize_redirect(self, request, redirect_uri):
        return _oauth.google.authorize_redirect(request, redirect_uri)

    def fetch_identity(self, request):
        """Return (uid, email, email_verified) for the authenticated user.

        authorize_access_token verifies the OAuth state and the id_token
        signature before returning, so the userinfo it hands back is trusted.
        """
        token = _oauth.google.authorize_access_token(request)
        info = token["userinfo"]
        return info["sub"], info["email"].lower(), bool(info.get("email_verified"))


class GitHubProvider:
    name = SocialAccount.Provider.GITHUB

    def authorize_redirect(self, request, redirect_uri):
        return _oauth.github.authorize_redirect(request, redirect_uri)

    def fetch_identity(self, request):
        """Return (uid, email, email_verified) for the authenticated user.

        GitHub isn't OIDC, so there's no id_token - we call the API for the
        account id and the verified primary email.
        """
        token = _oauth.github.authorize_access_token(request)
        client = _oauth.github

        uid = str(client.get("user", token=token).json()["id"])

        # The public profile email can be null or unverified; the emails
        # endpoint is the authoritative source of the verified primary address
        emails = client.get("user/emails", token=token).json()
        primary = next((e for e in emails if e.get("primary")), None)

        if primary is None:
            return uid, None, False
        return uid, primary["email"].lower(), bool(primary["verified"])
