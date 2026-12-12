from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .services import copy_starter_decks


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def give_new_user_starter_decks(sender, instance, created, raw=False, **kwargs):
    """Każde nowe konto dostaje własne kopie gotowych zestawów."""
    if created and not raw:
        copy_starter_decks(instance)
