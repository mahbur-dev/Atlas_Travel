"""User manager: email identity, role-aware creation helpers."""
from __future__ import annotations

from django.contrib.auth.models import BaseUserManager


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create(self, email: str, password: str | None, **extra):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).lower()
        extra.setdefault("role", "CUSTOMER")
        user = self.model(email=email, **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create(email, password, **extra)

    def create_staff(self, email: str, password: str, role: str = "ADMIN", **extra):
        if role == "CUSTOMER":
            raise ValueError("Staff users cannot hold a customer role.")
        extra["is_staff"] = True
        return self._create(email, password, role=role, **extra)

    def create_superuser(self, email: str, password: str, **extra):
        extra["is_staff"] = True
        extra["is_superuser"] = True
        extra["role"] = "SUPER_ADMIN"
        if extra.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        return self._create(email, password, **extra)

    def customers(self):
        return self.filter(role="CUSTOMER")

    def staff_members(self):
        return self.filter(is_staff=True, is_active=True)
