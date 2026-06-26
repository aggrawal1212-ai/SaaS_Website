from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.tenants.models import Tenant

from .services import ensure_checklist


@receiver(post_save, sender=Tenant)
def create_disclosure_checklist(sender, instance, created, **kwargs):
    """Every new tenant automatically receives the full UGC checklist."""
    if created:
        ensure_checklist(instance)
