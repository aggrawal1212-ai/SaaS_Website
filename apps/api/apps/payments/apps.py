from django.apps import AppConfig


class PaymentsConfig(AppConfig):
    """Stub app. Payment abstraction layer arrives in Phase 8 (see project plan)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.payments"
    label = "payments"
