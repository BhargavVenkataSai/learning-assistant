from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Custom user model inheriting from Django's AbstractUser.
    Enforces unique email address for all users.
    """
    email = models.EmailField(unique=True, help_text="User's primary email address.")

    REQUIRED_FIELDS = ["email"]

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        ordering = ["-date_joined"]

    def __str__(self):
        return self.username
