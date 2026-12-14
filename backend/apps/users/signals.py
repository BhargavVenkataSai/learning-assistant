from django.db.models.signals import post_save
from django.dispatch import receiver
from django.conf import settings
from apps.profiles.models import LearnerProfile


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_or_save_user_profile(sender, instance, created, **kwargs):
    """
    Signal receiver that creates a LearnerProfile whenever a new User is registered.
    """
    if created:
        LearnerProfile.objects.create(user=instance)
