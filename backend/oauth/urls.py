from django.urls import path

from oauth.views import (
    GitHubCallbackView,
    GitHubLinkView,
    GitHubLoginView,
    GoogleCallbackView,
    GoogleLinkView,
    GoogleLoginView,
    SocialAccountListView,
    SocialAccountUnlinkView,
)


urlpatterns = [
    path("google/login/", GoogleLoginView.as_view(), name="google_login"),
    path("google/link/", GoogleLinkView.as_view(), name="google_link"),
    path("google/callback/", GoogleCallbackView.as_view(), name="google_callback"),
    path("github/login/", GitHubLoginView.as_view(), name="github_login"),
    path("github/link/", GitHubLinkView.as_view(), name="github_link"),
    path("github/callback/", GitHubCallbackView.as_view(), name="github_callback"),
    path("accounts/", SocialAccountListView.as_view(), name="social_account_list"),
    path("accounts/unlink/<str:provider>/", SocialAccountUnlinkView.as_view(), name="social_account_unlink"),
]
