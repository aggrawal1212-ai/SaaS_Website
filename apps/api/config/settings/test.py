from .base import *  # noqa: F401,F403

DEBUG = False
ALLOWED_HOSTS = ["*"]
PLATFORM_BASE_DOMAIN = "heiplatform.local"

# Fast, dependency-free test database. PostgreSQL-specific features
# (e.g. full-text search, RLS) get their own integration tests later.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CELERY_TASK_ALWAYS_EAGER = True
MEDIA_ROOT = "/tmp/hei_saas_test_media"
