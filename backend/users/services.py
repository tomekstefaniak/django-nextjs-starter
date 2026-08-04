from django.shortcuts import get_object_or_404

from users.models import UserSession


class TokenExpiredError(Exception):
    pass


def get_valid_token_or_expire(model, token_id):
    """Fetch a token by id, deleting and raising if it's past its TTL."""
    token = get_object_or_404(model, id=token_id)
    if token.is_expired():
        token.delete()
        raise TokenExpiredError
    return token

def delete_sessions_for_user(user, exclude_session_key=None):
    """Force-logout every session belonging to this user."""
    sessions = UserSession.objects.filter(user=user)
    if exclude_session_key is not None:
        sessions = sessions.exclude(session_key=exclude_session_key)
    sessions.delete()
