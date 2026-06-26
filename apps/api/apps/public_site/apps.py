from django.apps import AppConfig


class PublicSiteConfig(AppConfig):
    """Public website content: pages, notices, gallery, contact directory.

    Gallery tables live here for now; they can be extracted into a
    dedicated app when the gallery grows richer features.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.public_site"
    label = "public_site"
