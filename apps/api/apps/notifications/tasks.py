from celery import shared_task

from .services import generate_disclosure_review_reminders


@shared_task
def generate_disclosure_review_reminders_task(window_days=14):
    """Celery wrapper for future production scheduling.

    Local testing can use the management command; production can enable this
    task through Celery beat after Redis/Celery are configured.
    """

    return generate_disclosure_review_reminders(window_days=window_days).as_dict()
