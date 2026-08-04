from django.contrib.auth import get_user_model, login

from oauth.models import SocialAccount


User = get_user_model()


class UnverifiedEmailError(Exception):
    """Raised when the provider reports the email as unverified."""


class LastLoginMethodError(Exception):
    """Raised when unlinking would leave the user with no way to log in."""


class AccountAlreadyLinkedError(Exception):
    """Raised when this provider account (uid) is already linked to a different user."""


class ProviderAlreadyLinkedError(Exception):
    """Raised when this user already has a different account of this provider
    linked - re-linking must go through unlink first, not silently replace it."""


class ProviderCollisionError(Exception):
    """Raised on social login when the email matches an existing user who
    already has a different account of this provider linked - whether that
    other account's email happens to coincide or was set up deliberately, we
    can neither auto-link (uq_user_provider) nor register a duplicate."""


def resolve_social_login(request, provider, uid, email, email_verified):
    # We only ever create or link accounts from a provider-verified address
    if not email_verified:
        raise UnverifiedEmailError()

    # This provider account is already linked - log straight into its user
    social = SocialAccount.objects.filter(provider=provider, uid=uid).first()
    if social is not None:
        if social.email != email:  # If email changed - update it for labeling
            social.email = email
            social.save(update_fields=["email"])
        login(request, social.user)
        return social.user

    # A verified email matching an existing account auto-links to it, so signing
    # in with the provider lands on the account already registered by email
    user = User.objects.filter(email__iexact=email).first()
    if user is None:
        # Brand new: create a passwordless account (create_user with no hash
        # sets an unusable password)
        user = User.objects.create_user(email=email)
    elif user.social_accounts.filter(provider=provider).exists():
        # This user already has a different account of this provider linked, so
        # a second one can't attach (uq_user_provider) - covers both an unrelated
        # provider account whose email coincides and one deliberately set up with
        # a different email than the account it's linked to
        raise ProviderCollisionError()

    SocialAccount.objects.create(user=user, provider=provider, uid=uid, email=email)
    login(request, user)
    return user


def link_social_account(user, provider, uid, email, email_verified):
    if not email_verified:
        raise UnverifiedEmailError()

    # This user already has a different account of this provider linked - refuse
    # rather than silently replacing it, unlinking is a separate, explicit action
    if user.social_accounts.filter(provider=provider).exists():
        raise ProviderAlreadyLinkedError()

    # This provider account is already someone's login method - refuse rather
    # than silently moving it, that would let one user hijack another's link
    social = SocialAccount.objects.filter(provider=provider, uid=uid).first()
    if social is not None and social.user_id != user.pk:
        raise AccountAlreadyLinkedError()

    SocialAccount.objects.update_or_create(
        user=user, provider=provider, defaults={"uid": uid, "email": email},
    )
    return user


def unlink_social_account(user, provider):
    social = user.social_accounts.filter(provider=provider).first()
    if social is None:
        return False

    # Removing this link must not lock the user out - they need to keep either
    # a usable password or another linked provider
    has_other_login = user.has_usable_password() or (
        user.social_accounts.exclude(pk=social.pk).exists()
    )
    if not has_other_login:
        raise LastLoginMethodError()

    social.delete()
    return True
