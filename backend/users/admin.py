from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group
from unfold.admin import ModelAdmin

from users.models import (
    AccountDeletionToken,
    EmailChangeToken,
    EmailVerificationToken,
    PasswordResetToken,
    User,
)


@admin.register(User)
class UserAdmin(ModelAdmin, BaseUserAdmin):
    ordering = ("email",)
    list_display = ("id", "email", "is_staff", "is_superuser", "is_active", "date_joined")
    search_fields = ("email",)

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Permissions", {"fields": ("is_staff", "is_superuser", "is_active", "groups", "user_permissions")}),
        ("Dates", {"fields": ("date_joined",)}),
    )
    readonly_fields = ("date_joined",)
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "password1", "password2")}),
    )


# These tokens are only ever created/deleted programmatically as part of the
# single-use email-confirmation flows - admin is read-only, for support/debugging

@admin.register(EmailVerificationToken)
class EmailVerificationTokenAdmin(ModelAdmin):
    list_display = ("id", "email", "created_at")
    search_fields = ("email",)
    readonly_fields = ("id", "email", "password", "created_at")

    def has_add_permission(self, request):
        return False


@admin.register(PasswordResetToken)
class PasswordResetTokenAdmin(ModelAdmin):
    list_display = ("id", "user", "created_at")
    search_fields = ("user__email",)
    readonly_fields = ("id", "user", "created_at")

    def has_add_permission(self, request):
        return False


@admin.register(AccountDeletionToken)
class AccountDeletionTokenAdmin(ModelAdmin):
    list_display = ("id", "user", "created_at")
    search_fields = ("user__email",)
    readonly_fields = ("id", "user", "created_at")

    def has_add_permission(self, request):
        return False


@admin.register(EmailChangeToken)
class EmailChangeTokenAdmin(ModelAdmin):
    list_display = ("id", "user", "new_email", "created_at")
    search_fields = ("user__email", "new_email")
    readonly_fields = ("id", "user", "new_email", "created_at")

    def has_add_permission(self, request):
        return False


# Registered by django.contrib.auth with the plain admin.ModelAdmin - re-register
# here with Unfold's so it matches the rest of the panel
admin.site.unregister(Group)


@admin.register(Group)
class GroupAdmin(ModelAdmin, BaseGroupAdmin):
    pass
