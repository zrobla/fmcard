from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Card
from .services import sync_consent_request


@receiver(post_save, sender=Card)
def ensure_consent_request(sender, instance, **kwargs):
    sync_consent_request(instance)
