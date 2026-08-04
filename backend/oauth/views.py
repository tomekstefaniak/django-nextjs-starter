import logging

from authlib.integrations.base_client import OAuthError
from django.conf import settings
from django.shortcuts import redirect
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from oauth.providers import GitHubProvider, GoogleProvider
from oauth.serializers import SocialAccountSerializer
from oauth.services import (
    AccountAlreadyLinkedError,
    LastLoginMethodError,
    ProviderAlreadyLinkedError,
    ProviderCollisionError,
    UnverifiedEmailError,
    link_social_account,
    resolve_social_login,
    unlink_social_account,
)

logger = logging.getLogger(__name__)


class BaseLoginView(APIView):
    provider_class = None
    callback_path = None

    def get(self, request):
        request.session["oauth_intent"] = "login"
        redirect_uri = request.build_absolute_uri(self.callback_path)
        return self.provider_class().authorize_redirect(request, redirect_uri)


class BaseLinkView(APIView):
    permission_classes = [IsAuthenticated]
    provider_class = None
    callback_path = None

    def get(self, request):
        # Fast fail before sending the user to the provider - link_social_account
        # re-checks this at save time too, since a second tab could race past this
        if request.user.social_accounts.filter(provider=self.provider_class.name).exists():
            return redirect(f"{settings.APP_URL}/account?error=provider_already_linked")

        request.session["oauth_intent"] = "link"
        redirect_uri = request.build_absolute_uri(self.callback_path)
        return self.provider_class().authorize_redirect(request, redirect_uri)


class BaseCallbackView(APIView):
    provider_class = None

    def get(self, request):
        # Set by BaseLoginView/BaseLinkView before the redirect to the
        # provider - defaults to login so a stray/expired session fails safe
        intent = request.session.pop("oauth_intent", "login")
        provider = self.provider_class()

        if intent == "link":
            return self._handle_link(request, provider)
        return self._handle_login(request, provider)

    def _handle_login(self, request, provider):
        try:
            uid, email, verified = provider.fetch_identity(request)
            resolve_social_login(request, provider.name, uid, email, verified)
        except UnverifiedEmailError:
            return redirect(f"{settings.APP_URL}/login?error=unverified_email")
        except ProviderCollisionError:
            return redirect(f"{settings.APP_URL}/login?error=provider_collision")
        except OAuthError:
            # The user cancelled on the provider's consent screen
            return redirect(f"{settings.APP_URL}/login?error=oauth_cancelled")
        except Exception as e:
            logger.error("OAuth login failed for provider %s: %s", provider.name, e)
            return redirect(f"{settings.APP_URL}/login?error=oauth_failed")

        return redirect(f"{settings.APP_URL}/")

    def _handle_link(self, request, provider):
        try:
            uid, email, verified = provider.fetch_identity(request)
            link_social_account(request.user, provider.name, uid, email, verified)
        except UnverifiedEmailError:
            return redirect(f"{settings.APP_URL}/account?error=unverified_email")
        except ProviderAlreadyLinkedError:
            return redirect(f"{settings.APP_URL}/account?error=provider_already_linked")
        except AccountAlreadyLinkedError:
            return redirect(f"{settings.APP_URL}/account?error=account_already_linked")
        except OAuthError:
            # The user cancelled on the provider's consent screen
            return redirect(f"{settings.APP_URL}/account?error=oauth_cancelled")
        except Exception as e:
            logger.error("OAuth link failed for provider %s: %s", provider.name, e)
            return redirect(f"{settings.APP_URL}/account?error=oauth_failed")

        return redirect(f"{settings.APP_URL}/account")


class GoogleLoginView(BaseLoginView):
    provider_class = GoogleProvider
    callback_path = "/api/oauth/google/callback/"


class GoogleLinkView(BaseLinkView):
    provider_class = GoogleProvider
    callback_path = "/api/oauth/google/callback/"


class GoogleCallbackView(BaseCallbackView):
    provider_class = GoogleProvider


class GitHubLoginView(BaseLoginView):
    provider_class = GitHubProvider
    callback_path = "/api/oauth/github/callback/"


class GitHubLinkView(BaseLinkView):
    provider_class = GitHubProvider
    callback_path = "/api/oauth/github/callback/"


class GitHubCallbackView(BaseCallbackView):
    provider_class = GitHubProvider


class SocialAccountListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        accounts = request.user.social_accounts.all()
        serializer = SocialAccountSerializer(accounts, many=True)

        return Response(serializer.data)


class SocialAccountUnlinkView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, provider):
        try:
            removed = unlink_social_account(request.user, provider)
        except LastLoginMethodError:
            # Refuse - this is the user's only remaining way to log in
            return Response(status=status.HTTP_409_CONFLICT)

        if not removed:
            return Response(status=status.HTTP_404_NOT_FOUND)

        return Response(status=status.HTTP_204_NO_CONTENT)
