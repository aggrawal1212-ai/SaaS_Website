"""SQLite-backed local settings for fast manual testing without Docker.

This setting is intentionally for developer workstations only. PostgreSQL
remains the production and Docker default because tenant isolation hardening
will later use PostgreSQL-specific features such as Row-Level Security.
"""
from .base import *  # noqa: F401,F403

DEBUG = True
SECRET_KEY = "dev-local-insecure-secret-key-for-sqlite-smoke-tests-2026"
ALLOWED_HOSTS = ["*"]
CORS_ALLOW_ALL_ORIGINS = True

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",  # noqa: F405
        "OPTIONS": {
            # The local dashboard can issue several API requests at once.
            # A longer timeout avoids transient SQLite writer-lock failures
            # during local-only manual testing. PostgreSQL remains the
            # recommended database for Docker and production-like testing.
            "timeout": 20,
        },
    }
}

CELERY_TASK_ALWAYS_EAGER = True
