from django.apps import AppConfig


class DisclosuresConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.disclosures"
    label = "disclosures"

    def ready(self):
        from . import signals  # noqa: F401
