from django.contrib.auth.base_user import BaseUserManager


class UserManager(BaseUserManager):
    """Manager for a User that logs in by email instead of username"""

    use_in_migrations = True

    def create_user(self, email, password_hash=None, **extra_fields):
        """Create a regular user from an already-hashed password, or with no
        usable password when password_hash is None (e.g. OAuth signups)."""
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)

        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)

        if password_hash is None:
            # Assigning password=None would leave a literal None in a NOT NULL
            # column; set_unusable_password stores make_password(None) ("!..."),
            # the value Django treats as "no password"
            user.set_unusable_password()
        else:
            user.password = password_hash  # already hashed, stored as-is

        user.save(using=self._db)

        return user

    def create_superuser(self, email, password, **extra_fields):
        """Create a superuser from a plaintext password, typically via createsuperuser"""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True")

        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)  # hashes password here, unlike create_user
        user.save(using=self._db)

        return user
