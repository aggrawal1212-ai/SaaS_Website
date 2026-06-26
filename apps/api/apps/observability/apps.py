from django.apps import AppConfig


class ObservabilityConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.observability"
    verbose_name = "Observability"

    def ready(self):
        # Celery may not be active in every local/test setting. Signal wiring is
        # intentionally optional so the Django app remains dependency-light.
        try:
            from .celery_signals import connect_observability_signals

            connect_observability_signals()
        except Exception:
            # Startup must not fail because observability hooks are optional.
            pass
