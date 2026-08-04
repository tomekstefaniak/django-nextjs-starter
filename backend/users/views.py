import logging

from django.conf import settings
from django.contrib.auth import (
    authenticate,
    login,
    logout,
    update_session_auth_hash,
)
from django.contrib.auth.hashers import make_password
from django.core.mail import send_mail
from django.db import IntegrityError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from billing.services import update_customer_email
from users.models import (
    AccountDeletionToken,
    EmailChangeToken,
    EmailVerificationToken,
    PasswordResetToken,
    User,
)
from users.serializers import (
    ChangeEmailSerializer,
    ChangePasswordSerializer,
    ConfirmPasswordResetSerializer,
    LoginSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
    UserDetailSerializer,
)
from users.services import (
    TokenExpiredError,
    get_valid_token_or_expire,
    delete_sessions_for_user,
)

logger = logging.getLogger(__name__)


class RegisterView(APIView):
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"].lower()
        password = serializer.validated_data["password"]

        # Silently skip if email is taken, so registration can't be used to enumerate accounts
        if not User.objects.filter(email__iexact=email).exists():
            verification = EmailVerificationToken.objects.create(
                email=email,
                password=make_password(password),  # Store the hash, never the raw password
            )
            send_mail(
                subject="Confirm your account",
                message=f"{settings.APP_URL}/register/confirm/{verification.id}/",
                from_email=None,
                recipient_list=[email],
            )

        # Same response either way, so the caller can't tell which branch ran
        return Response(status=status.HTTP_200_OK)

class ConfirmRegistrationView(APIView):
    def post(self, request, token):
        try:
            verification = get_valid_token_or_expire(EmailVerificationToken, token)  # 404 unknown/already-used, 410 expired (deleted below)
        except TokenExpiredError:
            return Response(status=status.HTTP_410_GONE)

        # Someone else may have registered this email while the token was outstanding
        if User.objects.filter(email__iexact=verification.email).exists():
            verification.delete()
            return Response(status=status.HTTP_409_CONFLICT)

        try:
            user = User.objects.create_user(
                email=verification.email,
                password_hash=verification.password,  # Already hashed, not re-hashed here
            )
        except IntegrityError:
            # Race between the check above and this insert, DB constraint is the final guard
            return Response(status=status.HTTP_409_CONFLICT)

        verification.delete()  # Token is single-use

        login(request, user)  # Sign the user in right away, no separate login step needed

        return Response(status=status.HTTP_201_CREATED)

class LoginView(APIView):
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"].lower()
        password = serializer.validated_data["password"]

        # Despite USERNAME_FIELD = "email", authenticate() still takes it as `username`
        user = authenticate(request, username=email, password=password)

        if user is None:
            # Same error for unknown email and wrong password, don't reveal which one it was
            return Response(status=status.HTTP_401_UNAUTHORIZED)

        login(request, user)  # Creates the session and sets the cookie

        return Response(status=status.HTTP_200_OK)

class LogoutView(APIView):
    def post(self, request):
        logout(request)  # Clears the session and cookie

        return Response(status=status.HTTP_200_OK)

class ResetPasswordView(APIView):
    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"].lower()

        # Silently skip if there's no such account, same enumeration guard as registration
        user = User.objects.filter(email__iexact=email).first()
        if user is not None:
            reset = PasswordResetToken.objects.create(user=user)
            send_mail(
                subject="Reset your password",
                message=f"{settings.APP_URL}/password/reset/confirm/{reset.id}/",
                from_email=None,
                recipient_list=[email],
            )

        return Response(status=status.HTTP_200_OK)

class ConfirmPasswordResetView(APIView):
    def post(self, request, token):
        try:
            reset = get_valid_token_or_expire(PasswordResetToken, token)  # 404 unknown/already-used, 410 expired (deleted below)
        except TokenExpiredError:
            return Response(status=status.HTTP_410_GONE)

        serializer = ConfirmPasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = reset.user
        user.set_password(serializer.validated_data["password"])
        user.save()

        reset.delete()  # Token is single-use

        # Notify the account owner, so a reset they didn't initiate is visible to them
        send_mail(
            subject="Your password was reset",
            message="Your password was just reset. If this wasn't you, contact support immediately.",
            from_email=None,
            recipient_list=[user.email],
        )

        delete_sessions_for_user(user)  # A password reset revokes every existing session first

        login(request, user)  # Then sign the user back in on this device

        return Response(status=status.HTTP_200_OK)

class UserDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserDetailSerializer(request.user)

        return Response(serializer.data)

class DeleteAccountView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        deletion = AccountDeletionToken.objects.create(user=request.user)
        send_mail(
            subject="Confirm your account deletion",
            message=f"{settings.APP_URL}/delete/confirm/{deletion.id}/",
            from_email=None,
            recipient_list=[request.user.email],
        )

        return Response(status=status.HTTP_200_OK)

class ConfirmDeleteAccountView(APIView):
    def post(self, request, token):
        try:
            deletion = get_valid_token_or_expire(AccountDeletionToken, token)  # 404 unknown/already-used, 410 expired (deleted below)
        except TokenExpiredError:
            return Response(status=status.HTTP_410_GONE)

        user = deletion.user
        email = user.email  # Grab it before the row is gone - needed for the confirmation mail below
        user.delete()  # Cascades to this user's sessions and PasswordResetToken/AccountDeletionToken rows

        # Sent after the delete succeeds, so we never tell someone their account is gone when it isn't
        send_mail(
            subject="Your account was deleted",
            message="Your account and its data have been deleted. If this wasn't you, contact support immediately.",
            from_email=None,
            recipient_list=[email],
        )

        return Response(status=status.HTTP_200_OK)

class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if not request.user.check_password(serializer.validated_data["old_password"]):
            return Response(status=status.HTTP_403_FORBIDDEN)

        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save()

        update_session_auth_hash(request, request.user)  # Keeps the current session logged in, updating django's _auth_user_hash
        delete_sessions_for_user(request.user, exclude_session_key=request.session.session_key)

        return Response(status=status.HTTP_200_OK)

class RevokeSessionsView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        delete_sessions_for_user(request.user, exclude_session_key=request.session.session_key)

        return Response(status=status.HTTP_200_OK)

class ChangeEmailView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangeEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if not request.user.check_password(serializer.validated_data["password"]):
            return Response(status=status.HTTP_403_FORBIDDEN)

        new_email = serializer.validated_data["new_email"].lower()

        # Silently skip if the address is taken, same enumeration guard as registration
        if not User.objects.filter(email__iexact=new_email).exists():
            change = EmailChangeToken.objects.create(user=request.user, new_email=new_email)
            send_mail(
                subject="Confirm your new email address",
                message=f"{settings.APP_URL}/email/change/confirm/{change.id}/",
                from_email=None,
                recipient_list=[new_email],
            )

        return Response(status=status.HTTP_200_OK)

class ConfirmChangeEmailView(APIView):
    def post(self, request, token):
        try:
            change = get_valid_token_or_expire(EmailChangeToken, token)  # 404 unknown/already-used, 410 expired (deleted below)
        except TokenExpiredError:
            return Response(status=status.HTTP_410_GONE)

        # Someone else may have taken this email while the token was outstanding
        if User.objects.filter(email__iexact=change.new_email).exists():
            change.delete()
            return Response(status=status.HTTP_409_CONFLICT)

        user = change.user
        old_email = user.email  # Capture before overwrite - the alert below goes to the previous address
        user.email = change.new_email

        try:
            user.save()
        except IntegrityError:
            # Race between the check above and this save, DB constraint is the final guard
            return Response(status=status.HTTP_409_CONFLICT)

        change.delete()  # Token is single-use

        # Alert the previous address, so losing control of an email address is noticed by its real owner
        send_mail(
            subject="Your email address was changed",
            message=f"The email address on your account was changed to {user.email}. If this wasn't you, contact support immediately.",
            from_email=None,
            recipient_list=[old_email],
        )

        try:
            update_customer_email(user)
        except Exception:
            # Our email change already succeeded - Stripe is a mirror, not the source of truth
            logger.exception("Failed to update Stripe customer email for user %s", user.id)

        return Response(status=status.HTTP_200_OK)
