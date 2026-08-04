from django.contrib.sessions.backends.db import SessionStore as DBStore


class SessionStore(DBStore):
    """DB session store backed by UserSession, stamping the logged-in user's id.

    Everything (signing, expiry, session_data encoding) is inherited from the
    stock DB backend - the only additions are which model to use and copying
    _auth_user_id, which Django's login() already puts in session_data, into
    the model's user FK.
    """

    @classmethod
    def get_model_class(cls):
        from users.models import UserSession

        return UserSession

    def create_model_instance(self, data):
        obj = super().create_model_instance(data)
        # Anonymous sessions have no _auth_user_id, so user_id stays null
        obj.user_id = data.get("_auth_user_id")
        return obj
