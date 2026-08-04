import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.contrib.sessions.base_session import AbstractBaseSession
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from users.managers import UserManager


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)

    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    date_joined = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                name="uq_user_email_ci",
            )
        ]

    def __str__(self):
        return str(self.id)


class EmailVerificationToken(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField()
    password = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)

    def is_expired(self):
        ttl = timedelta(minutes=settings.EMAIL_VERIFICATION_TOKEN_TTL_MINUTES)
        return timezone.now() >= self.created_at + ttl


class PasswordResetToken(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    def is_expired(self):
        ttl = timedelta(minutes=settings.PASSWORD_RESET_TOKEN_TTL_MINUTES)
        return timezone.now() >= self.created_at + ttl


class AccountDeletionToken(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    def is_expired(self):
        ttl = timedelta(minutes=settings.ACCOUNT_DELETION_TOKEN_TTL_MINUTES)
        return timezone.now() >= self.created_at + ttl


class EmailChangeToken(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    new_email = models.EmailField()
    created_at = models.DateTimeField(auto_now_add=True)

    def is_expired(self):
        ttl = timedelta(minutes=settings.EMAIL_CHANGE_TOKEN_TTL_MINUTES)
        return timezone.now() >= self.created_at + ttl


class UserSession(AbstractBaseSession):
    # Drop-in for django.contrib.sessions' Session, plus a user FK. The id is
    # denormalized from _auth_user_id (already inside the encoded session_data)
    # so we can revoke a user's sessions with an indexed query instead of
    # decoding every row, and so deleting a user cascades to their sessions
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,  # anonymous sessions (no login) carry no user
        related_name="sessions",
    )

    @classmethod
    def get_session_store_class(cls):
        from users.session_store import SessionStore

        return SessionStore
