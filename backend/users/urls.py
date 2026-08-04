from django.urls import path

from users.views import (
    ChangeEmailView,
    ChangePasswordView,
    ConfirmChangeEmailView,
    ConfirmDeleteAccountView,
    ConfirmPasswordResetView,
    ConfirmRegistrationView,
    DeleteAccountView,
    LoginView,
    LogoutView,
    RegisterView,
    ResetPasswordView,
    RevokeSessionsView,
    UserDetailView,
)


urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("register/confirm/<uuid:token>/", ConfirmRegistrationView.as_view(), name="confirm_registration"),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("password/reset/", ResetPasswordView.as_view(), name="password_reset"),
    path("password/reset/confirm/<uuid:token>/", ConfirmPasswordResetView.as_view(), name="password_reset_confirm"),
    path("password/change/", ChangePasswordView.as_view(), name="password_change"),
    path("me/", UserDetailView.as_view(), name="me"),
    path("delete/", DeleteAccountView.as_view(), name="delete_account"),
    path("delete/confirm/<uuid:token>/", ConfirmDeleteAccountView.as_view(), name="confirm_delete_account"),
    path("email/change/", ChangeEmailView.as_view(), name="change_email"),
    path("email/change/confirm/<uuid:token>/", ConfirmChangeEmailView.as_view(), name="confirm_change_email"),
    path("sessions/revoke/", RevokeSessionsView.as_view(), name="revoke_sessions"),
]
