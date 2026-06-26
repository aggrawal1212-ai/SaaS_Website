from celery import shared_task
from django.utils import timezone


@shared_task
def flag_expired_disclosures():
    """Daily job: flag published items whose review due date has passed.

    Notification emails to disclosure owners arrive with the notifications
    module; the status change already surfaces on the compliance dashboard.
    """
    from .models import TenantDisclosureItem

    now = timezone.now()
    count = TenantDisclosureItem.objects.filter(
        status=TenantDisclosureItem.Status.PUBLISHED,
        next_review_due_at__isnull=False,
        next_review_due_at__lt=now,
    ).update(status=TenantDisclosureItem.Status.EXPIRED, updated_at=now)
    return count
