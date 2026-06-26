"""Base Django settings for the HEI SaaS platform API."""
import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-insecure-secret-key-change-me-local-only-2026")
DEBUG = False
ALLOWED_HOSTS = [h for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",") if h]

# P10 Part 4 deployment/readiness metadata. Defaults stay local-safe; production
# checks become strict only when DEPLOYMENT_ENVIRONMENT is staging/production or
# PRODUCTION_READINESS_STRICT=1.
DEPLOYMENT_ENVIRONMENT = os.environ.get("DEPLOYMENT_ENVIRONMENT", "local")
DEPLOYMENT_RELEASE_ID = os.environ.get("DEPLOYMENT_RELEASE_ID", "")
PRODUCTION_READINESS_STRICT = os.environ.get("PRODUCTION_READINESS_STRICT", "0").lower() in {"1", "true", "yes"}
# P11 Part 4 deployment architecture and CI/CD metadata. These variables are
# reported by p11_deployment_check and stay local-safe by default.
DEPLOYMENT_PROVIDER = os.environ.get("DEPLOYMENT_PROVIDER", "local")
DEPLOYMENT_REGION = os.environ.get("DEPLOYMENT_REGION", "")
DEPLOYMENT_ARTIFACT_TAG = os.environ.get("DEPLOYMENT_ARTIFACT_TAG", "")
DEPLOYMENT_ROLLBACK_REFERENCE = os.environ.get("DEPLOYMENT_ROLLBACK_REFERENCE", "")
DEPLOYMENT_WORKER_PROCESS_ENABLED = os.environ.get("DEPLOYMENT_WORKER_PROCESS_ENABLED", "0").lower() in {"1", "true", "yes"}
DEPLOYMENT_MANUAL_APPROVAL_REQUIRED = os.environ.get("DEPLOYMENT_MANUAL_APPROVAL_REQUIRED", "1").lower() not in {"0", "false", "no"}
API_PUBLIC_URL = os.environ.get("API_PUBLIC_URL", "http://localhost:8000")

# P12 Part 1 release confidence matrix. Keep non-strict locally; staging/production
# release gates can pass --strict to require manual evidence before approval.
RELEASE_CONFIDENCE_STRICT = os.environ.get("RELEASE_CONFIDENCE_STRICT", "0").lower() in {"1", "true", "yes"}

# Base domain used to resolve tenants from subdomains, e.g. abc.heiplatform.local
PLATFORM_BASE_DOMAIN = os.environ.get("PLATFORM_BASE_DOMAIN", "heiplatform.local")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third party
    "rest_framework",
    "corsheaders",
    # Platform apps
    "apps.core",
    "apps.tenants",
    "apps.accounts",
    "apps.rbac",
    "apps.modules",
    "apps.audit",
    "apps.observability.apps.ObservabilityConfig",
    "apps.security.apps.SecurityConfig",
    "apps.notifications",
    "apps.documents",
    "apps.disclosures",
    "apps.search",
    "apps.public_site",
    "apps.website_config",
    "apps.academics",
    "apps.people",
    "apps.committees",
    # Future module stubs (kept empty by design, see project plan section 13)
    "apps.admissions",
    "apps.payments",
    "apps.exams",
]

AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "apps.security.middleware.SecurityHeadersMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Tenant identity is resolved server-side; the frontend is never trusted.
    "apps.tenants.middleware.TenantResolutionMiddleware",
    "apps.observability.middleware.ObservabilityMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "hei_saas"),
        "USER": os.environ.get("POSTGRES_USER", "hei_saas"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "hei_saas"),
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.authentication.SessionVersionJWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
    # P10 security hardening: DRF throttles are enabled by default and can be
    # tuned per environment without adding a new dependency.
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": os.environ.get("DRF_ANON_THROTTLE_RATE", "120/min"),
        "user": os.environ.get("DRF_USER_THROTTLE_RATE", "600/min"),
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=60),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
}

CELERY_BROKER_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
CELERY_RESULT_BACKEND = CELERY_BROKER_URL
CELERY_TASK_ALWAYS_EAGER = False

CORS_ALLOWED_ORIGINS = [o for o in os.environ.get("CORS_ALLOWED_ORIGINS", "").split(",") if o]
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",") if o]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

CELERY_BEAT_SCHEDULE = {
    "flag-expired-disclosures": {
        "task": "apps.disclosures.tasks.flag_expired_disclosures",
        "schedule": 60 * 60 * 24,  # daily
    },
    "generate-disclosure-review-reminders": {
        "task": "apps.notifications.tasks.generate_disclosure_review_reminders_task",
        "schedule": 60 * 60 * 24,  # daily
    },
}

# P7 scheduled media/document lifecycle jobs. These can be disabled in local
# development while keeping the task definitions available for manual testing.
MEDIA_SCHEDULED_JOBS_ENABLED = os.environ.get("MEDIA_SCHEDULED_JOBS_ENABLED", "0").lower() in {"1", "true", "yes"}
MEDIA_PROCESS_JOBS_INTERVAL_SECONDS = int(os.environ.get("MEDIA_PROCESS_JOBS_INTERVAL_SECONDS", "300"))
MEDIA_QUEUE_DERIVATIVES_INTERVAL_SECONDS = int(os.environ.get("MEDIA_QUEUE_DERIVATIVES_INTERVAL_SECONDS", str(60 * 60)))
MEDIA_LIFECYCLE_SCAN_INTERVAL_SECONDS = int(os.environ.get("MEDIA_LIFECYCLE_SCAN_INTERVAL_SECONDS", str(60 * 60 * 24)))
MEDIA_ARCHIVE_PURGE_INTERVAL_SECONDS = int(os.environ.get("MEDIA_ARCHIVE_PURGE_INTERVAL_SECONDS", str(60 * 60 * 24)))
MEDIA_CDN_INVALIDATION_INTERVAL_SECONDS = int(os.environ.get("MEDIA_CDN_INVALIDATION_INTERVAL_SECONDS", "300"))
MEDIA_BILLING_INTERVAL_SECONDS = int(os.environ.get("MEDIA_BILLING_INTERVAL_SECONDS", str(60 * 60 * 24)))
DOCUMENT_REVIEW_REMINDER_INTERVAL_SECONDS = int(os.environ.get("DOCUMENT_REVIEW_REMINDER_INTERVAL_SECONDS", str(60 * 60 * 24)))
MEDIA_AUDIT_REPORT_DELIVERY_INTERVAL_SECONDS = int(os.environ.get("MEDIA_AUDIT_REPORT_DELIVERY_INTERVAL_SECONDS", str(60 * 60 * 24 * 7)))

if MEDIA_SCHEDULED_JOBS_ENABLED:
    CELERY_BEAT_SCHEDULE.update({
        "documents-process-media-jobs": {
            "task": "documents.process_media_jobs",
            "schedule": MEDIA_PROCESS_JOBS_INTERVAL_SECONDS,
        },
        "documents-queue-due-derivatives": {
            "task": "documents.queue_due_derivatives",
            "schedule": MEDIA_QUEUE_DERIVATIVES_INTERVAL_SECONDS,
        },
        "documents-flag-due-lifecycle": {
            "task": "documents.flag_due_lifecycle",
            "schedule": MEDIA_LIFECYCLE_SCAN_INTERVAL_SECONDS,
        },
        "documents-purge-archived-media": {
            "task": "documents.purge_archived_media",
            "schedule": MEDIA_ARCHIVE_PURGE_INTERVAL_SECONDS,
        },
        "documents-process-cdn-invalidations": {
            "task": "documents.process_cdn_invalidations",
            "schedule": MEDIA_CDN_INVALIDATION_INTERVAL_SECONDS,
        },
        "documents-emit-media-billing-events": {
            "task": "documents.emit_media_billing_events",
            "schedule": MEDIA_BILLING_INTERVAL_SECONDS,
        },
        "documents-send-review-reminders": {
            "task": "documents.send_review_reminders",
            "schedule": DOCUMENT_REVIEW_REMINDER_INTERVAL_SECONDS,
        },
        "documents-deliver-media-audit-reports": {
            "task": "documents.deliver_media_audit_reports",
            "schedule": MEDIA_AUDIT_REPORT_DELIVERY_INTERVAL_SECONDS,
        },
    })

# P3 local authentication hardening defaults. Production can override these via environment.
AUTH_LOGIN_FAILURE_LIMIT = int(os.environ.get("AUTH_LOGIN_FAILURE_LIMIT", "5"))
AUTH_LOGIN_LOCKOUT_MINUTES = int(os.environ.get("AUTH_LOGIN_LOCKOUT_MINUTES", "15"))
AUTH_INVITATION_EXPIRY_DAYS = int(os.environ.get("AUTH_INVITATION_EXPIRY_DAYS", "7"))
AUTH_EMAIL_VERIFICATION_EXPIRY_DAYS = int(os.environ.get("AUTH_EMAIL_VERIFICATION_EXPIRY_DAYS", "3"))
FRONTEND_BASE_URL = os.environ.get("FRONTEND_BASE_URL", "http://localhost:3000")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# P9 observability foundation. These defaults are local/dependency-light and
# can later be wired to external APM/log shipping without changing API views.
OBSERVABILITY_ENABLED = os.environ.get("OBSERVABILITY_ENABLED", "1").lower() not in {"0", "false", "no"}
OBSERVABILITY_RECORD_API_REQUESTS = os.environ.get("OBSERVABILITY_RECORD_API_REQUESTS", "1").lower() not in {"0", "false", "no"}
OBSERVABILITY_EXCLUDED_PATH_PREFIXES = tuple(
    prefix.strip()
    for prefix in os.environ.get("OBSERVABILITY_EXCLUDED_PATH_PREFIXES", "/api/v1/observability/").split(",")
    if prefix.strip()
)
OBSERVABILITY_API_WINDOW_HOURS = int(os.environ.get("OBSERVABILITY_API_WINDOW_HOURS", "24"))
OBSERVABILITY_ERROR_WINDOW_DAYS = int(os.environ.get("OBSERVABILITY_ERROR_WINDOW_DAYS", "7"))
OBSERVABILITY_JOB_WINDOW_HOURS = int(os.environ.get("OBSERVABILITY_JOB_WINDOW_HOURS", "24"))
OBSERVABILITY_SLOW_REQUEST_MS = int(os.environ.get("OBSERVABILITY_SLOW_REQUEST_MS", "1000"))
OBSERVABILITY_STUCK_JOB_HOURS = int(os.environ.get("OBSERVABILITY_STUCK_JOB_HOURS", "2"))
OBSERVABILITY_ERROR_RATE_WARN_PERCENT = float(os.environ.get("OBSERVABILITY_ERROR_RATE_WARN_PERCENT", "2.0"))
OBSERVABILITY_ERROR_RATE_BLOCK_PERCENT = float(os.environ.get("OBSERVABILITY_ERROR_RATE_BLOCK_PERCENT", "10.0"))

# P9 Part 2 public analytics instrumentation. Visitor IPs are stored only as
# salted hashes; no raw public visitor IP address is retained in analytics rows.
PUBLIC_ANALYTICS_ENABLED = os.environ.get("PUBLIC_ANALYTICS_ENABLED", "1").lower() not in {"0", "false", "no"}
PUBLIC_ANALYTICS_DEFAULT_DAYS = int(os.environ.get("PUBLIC_ANALYTICS_DEFAULT_DAYS", "30"))
PUBLIC_ANALYTICS_HEALTH_WINDOW_DAYS = int(os.environ.get("PUBLIC_ANALYTICS_HEALTH_WINDOW_DAYS", "30"))
PUBLIC_ANALYTICS_LOW_CONTENT_MIN_CHARS = int(os.environ.get("PUBLIC_ANALYTICS_LOW_CONTENT_MIN_CHARS", "250"))
PUBLIC_ANALYTICS_NO_RESULT_SEARCH_WARN_COUNT = int(os.environ.get("PUBLIC_ANALYTICS_NO_RESULT_SEARCH_WARN_COUNT", "5"))
PUBLIC_ANALYTICS_IP_HASH_SALT = os.environ.get("PUBLIC_ANALYTICS_IP_HASH_SALT", SECRET_KEY)

# P10 Part 2 security/privacy hardening foundation. These remain environment
# driven so local testing is not blocked while production can enforce stricter
# headers, cookies, HTTPS and privacy request handling.
SECURITY_HEADERS_ENABLED = os.environ.get("SECURITY_HEADERS_ENABLED", "1").lower() not in {"0", "false", "no"}
SECURITY_CONTENT_SECURITY_POLICY = os.environ.get(
    "SECURITY_CONTENT_SECURITY_POLICY",
    "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
)
SECURITY_REFERRER_POLICY = os.environ.get("SECURITY_REFERRER_POLICY", "strict-origin-when-cross-origin")
SECURITY_PERMISSIONS_POLICY = os.environ.get("SECURITY_PERMISSIONS_POLICY", "camera=(), microphone=(), geolocation=()")
SECURITY_CROSS_ORIGIN_OPENER_POLICY = os.environ.get("SECURITY_CROSS_ORIGIN_OPENER_POLICY", "same-origin")
SECURE_SSL_REDIRECT = os.environ.get("SECURE_SSL_REDIRECT", "0").lower() in {"1", "true", "yes"}
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", "0"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = os.environ.get("SECURE_HSTS_INCLUDE_SUBDOMAINS", "0").lower() in {"1", "true", "yes"}
SECURE_HSTS_PRELOAD = os.environ.get("SECURE_HSTS_PRELOAD", "0").lower() in {"1", "true", "yes"}
SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0").lower() in {"1", "true", "yes"}
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = os.environ.get("SESSION_COOKIE_SAMESITE", "Lax")
CSRF_COOKIE_SECURE = os.environ.get("CSRF_COOKIE_SECURE", "0").lower() in {"1", "true", "yes"}
CSRF_COOKIE_HTTPONLY = os.environ.get("CSRF_COOKIE_HTTPONLY", "0").lower() in {"1", "true", "yes"}
CSRF_COOKIE_SAMESITE = os.environ.get("CSRF_COOKIE_SAMESITE", "Lax")
X_FRAME_OPTIONS = os.environ.get("X_FRAME_OPTIONS", "DENY")
DRF_ANON_THROTTLE_RATE = os.environ.get("DRF_ANON_THROTTLE_RATE", "120/min")
DRF_USER_THROTTLE_RATE = os.environ.get("DRF_USER_THROTTLE_RATE", "600/min")
PRIVACY_DSR_DUE_DAYS = int(os.environ.get("PRIVACY_DSR_DUE_DAYS", "30"))
PRIVACY_IDENTIFIER_HASH_SALT = os.environ.get("PRIVACY_IDENTIFIER_HASH_SALT", SECRET_KEY)
PRIVACY_STORE_REQUESTER_EMAIL = os.environ.get("PRIVACY_STORE_REQUESTER_EMAIL", "0").lower() in {"1", "true", "yes"}
# P10 Part 3 CSP/dependency-scan closeout. CSP reports are stored without raw
# visitor IP addresses. Dependency scans are execute-disabled unless explicitly
# enabled by environment for local/CI use.
SECURITY_CSP_REPORTS_ENABLED = os.environ.get("SECURITY_CSP_REPORTS_ENABLED", "1").lower() not in {"0", "false", "no"}
SECURITY_CSP_REPORT_ONLY = os.environ.get("SECURITY_CSP_REPORT_ONLY", "0").lower() in {"1", "true", "yes"}
SECURITY_CSP_REPORT_URI = os.environ.get("SECURITY_CSP_REPORT_URI", "/api/v1/security/csp-reports/")
SECURITY_CSP_REPORT_RETENTION_DAYS = int(os.environ.get("SECURITY_CSP_REPORT_RETENTION_DAYS", "90"))
SECURITY_CSP_REPORT_WINDOW_DAYS = int(os.environ.get("SECURITY_CSP_REPORT_WINDOW_DAYS", "14"))
SECURITY_CSP_REPORT_SAMPLE_MAX_LENGTH = int(os.environ.get("SECURITY_CSP_REPORT_SAMPLE_MAX_LENGTH", "512"))
SECURITY_CSP_NEW_REPORT_BLOCK_THRESHOLD = int(os.environ.get("SECURITY_CSP_NEW_REPORT_BLOCK_THRESHOLD", "50"))
SECURITY_DEPENDENCY_SCAN_EXECUTE_ENABLED = os.environ.get("SECURITY_DEPENDENCY_SCAN_EXECUTE_ENABLED", "0").lower() in {"1", "true", "yes"}
SECURITY_DEPENDENCY_SCAN_TIMEOUT_SECONDS = int(os.environ.get("SECURITY_DEPENDENCY_SCAN_TIMEOUT_SECONDS", "120"))

# P9 Part 3 audit/support operations. Impersonation remains disabled by default;
# support access grants only record an auditable approval window.
AUDIT_LOG_RETENTION_DAYS = int(os.environ.get("AUDIT_LOG_RETENTION_DAYS", "365"))
AUDIT_LOG_EXPORT_RETENTION_DAYS = int(os.environ.get("AUDIT_LOG_EXPORT_RETENTION_DAYS", "90"))
AUDIT_LOG_AUTOMATIC_DELETION_ENABLED = os.environ.get("AUDIT_LOG_AUTOMATIC_DELETION_ENABLED", "0").lower() in {"1", "true", "yes"}
SUPPORT_ACCESS_DEFAULT_HOURS = int(os.environ.get("SUPPORT_ACCESS_DEFAULT_HOURS", "4"))
SUPPORT_ACCESS_MAX_HOURS = int(os.environ.get("SUPPORT_ACCESS_MAX_HOURS", "24"))
SUPPORT_IMPERSONATION_ENABLED = os.environ.get("SUPPORT_IMPERSONATION_ENABLED", "0").lower() in {"1", "true", "yes"}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "structured": {
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s request_id=%(request_id)s tenant=%(tenant_slug)s path=%(path)s status=%(status_code)s duration_ms=%(duration_ms)s",
        },
        "standard": {
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
        "structured_console": {
            "class": "logging.StreamHandler",
            "formatter": "structured",
        },
    },
    "root": {"handlers": ["console"], "level": os.environ.get("DJANGO_LOG_LEVEL", "INFO")},
    "loggers": {
        "django": {"handlers": ["console"], "level": os.environ.get("DJANGO_LOG_LEVEL", "INFO"), "propagate": False},
        "hei_saas.request": {"handlers": ["structured_console"], "level": os.environ.get("REQUEST_LOG_LEVEL", "INFO"), "propagate": False},
        "hei_saas.observability": {"handlers": ["console"], "level": os.environ.get("OBSERVABILITY_LOG_LEVEL", "INFO"), "propagate": False},
    },
}

# P7 media delivery / derivative defaults. Local dev can use these without cloud SDKs.
MEDIA_STORAGE_BACKEND = os.environ.get("MEDIA_STORAGE_BACKEND", "local")
MEDIA_SIGNED_URL_TTL_SECONDS = int(os.environ.get("MEDIA_SIGNED_URL_TTL_SECONDS", "900"))
MEDIA_CDN_BASE_URL = os.environ.get("MEDIA_CDN_BASE_URL", "")
MEDIA_PUBLIC_CACHE_SECONDS = int(os.environ.get("MEDIA_PUBLIC_CACHE_SECONDS", str(60 * 60 * 24 * 30)))
MEDIA_DERIVATIVE_CACHE_SECONDS = int(os.environ.get("MEDIA_DERIVATIVE_CACHE_SECONDS", str(60 * 60 * 24 * 30)))
MEDIA_PRIVATE_CACHE_CONTROL = os.environ.get("MEDIA_PRIVATE_CACHE_CONTROL", "no-store")
MEDIA_DERIVATIVE_WORKER_MODE = os.environ.get("MEDIA_DERIVATIVE_WORKER_MODE", "in_process_optional_pillow")
MEDIA_DERIVATIVE_DEFAULT_FORMAT = os.environ.get("MEDIA_DERIVATIVE_DEFAULT_FORMAT", "original")
MEDIA_DERIVATIVE_QUALITY = int(os.environ.get("MEDIA_DERIVATIVE_QUALITY", "82"))
MEDIA_S3_BUCKET = os.environ.get("MEDIA_S3_BUCKET", os.environ.get("AWS_STORAGE_BUCKET_NAME", ""))
MEDIA_S3_REGION = os.environ.get("MEDIA_S3_REGION", os.environ.get("AWS_S3_REGION_NAME", ""))
MEDIA_GCS_BUCKET = os.environ.get("MEDIA_GCS_BUCKET", os.environ.get("GS_BUCKET_NAME", ""))
MEDIA_JOBS_ENABLED = os.environ.get("MEDIA_JOBS_ENABLED", "1").lower() not in {"0", "false", "no"}
MEDIA_JOBS_DISPATCH_MODE = os.environ.get("MEDIA_JOBS_DISPATCH_MODE", "local")
MEDIA_JOB_BATCH_SIZE = int(os.environ.get("MEDIA_JOB_BATCH_SIZE", "25"))
MEDIA_JOB_MAX_ATTEMPTS = int(os.environ.get("MEDIA_JOB_MAX_ATTEMPTS", "3"))
MEDIA_ARCHIVE_RETENTION_DAYS = int(os.environ.get("MEDIA_ARCHIVE_RETENTION_DAYS", "90"))
MEDIA_DIRECT_UPLOADS_ENABLED = os.environ.get("MEDIA_DIRECT_UPLOADS_ENABLED", "0").lower() in {"1", "true", "yes"}
MEDIA_DIRECT_UPLOAD_MAX_BYTES = int(os.environ.get("MEDIA_DIRECT_UPLOAD_MAX_BYTES", str(100 * 1024 * 1024)))
MEDIA_DIRECT_UPLOAD_TTL_SECONDS = int(os.environ.get("MEDIA_DIRECT_UPLOAD_TTL_SECONDS", "900"))
# P7 Part 08 production media governance.
MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS = os.environ.get("MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS", "1").lower() not in {"0", "false", "no"}
MEDIA_DIRECT_UPLOAD_REQUIRE_CLEAN_SCAN = os.environ.get("MEDIA_DIRECT_UPLOAD_REQUIRE_CLEAN_SCAN", "0").lower() in {"1", "true", "yes"}
MEDIA_SCAN_CALLBACK_SHARED_SECRET = os.environ.get("MEDIA_SCAN_CALLBACK_SHARED_SECRET", "")
MEDIA_TENANT_STORAGE_QUOTA_BYTES = int(os.environ.get("MEDIA_TENANT_STORAGE_QUOTA_BYTES", "0"))
MEDIA_TENANT_FILE_QUOTA_COUNT = int(os.environ.get("MEDIA_TENANT_FILE_QUOTA_COUNT", "0"))
MEDIA_TENANT_PUBLIC_QUOTA_BYTES = int(os.environ.get("MEDIA_TENANT_PUBLIC_QUOTA_BYTES", "0"))
MEDIA_TENANT_PRIVATE_QUOTA_BYTES = int(os.environ.get("MEDIA_TENANT_PRIVATE_QUOTA_BYTES", "0"))
MEDIA_QUOTA_WARNING_THRESHOLD_PERCENT = int(os.environ.get("MEDIA_QUOTA_WARNING_THRESHOLD_PERCENT", "80"))
MEDIA_CDN_INVALIDATION_PROVIDER = os.environ.get("MEDIA_CDN_INVALIDATION_PROVIDER", "none")
MEDIA_CDN_INVALIDATION_ENABLED = os.environ.get("MEDIA_CDN_INVALIDATION_ENABLED", "0").lower() in {"1", "true", "yes"}
MEDIA_CDN_INVALIDATION_BATCH_SIZE = int(os.environ.get("MEDIA_CDN_INVALIDATION_BATCH_SIZE", "25"))
# P7 Part 09 provider execution remains dry-run by default for local/staging safety.
MEDIA_CDN_INVALIDATION_DRY_RUN = os.environ.get("MEDIA_CDN_INVALIDATION_DRY_RUN", "1").lower() not in {"0", "false", "no"}
MEDIA_CLOUDFLARE_ZONE_ID = os.environ.get("MEDIA_CLOUDFLARE_ZONE_ID", "")
MEDIA_CLOUDFLARE_API_TOKEN = os.environ.get("MEDIA_CLOUDFLARE_API_TOKEN", "")
MEDIA_CLOUDFRONT_DISTRIBUTION_ID = os.environ.get("MEDIA_CLOUDFRONT_DISTRIBUTION_ID", "")
MEDIA_GCP_PROJECT = os.environ.get("MEDIA_GCP_PROJECT", "")
MEDIA_GCP_CDN_URL_MAP = os.environ.get("MEDIA_GCP_CDN_URL_MAP", "")
MEDIA_STORAGE_LIFECYCLE_DRY_RUN = os.environ.get("MEDIA_STORAGE_LIFECYCLE_DRY_RUN", "1").lower() not in {"0", "false", "no"}
MEDIA_STORAGE_LIFECYCLE_PREFIX = os.environ.get("MEDIA_STORAGE_LIFECYCLE_PREFIX", "tenants/")
MEDIA_DIRECT_UPLOAD_ABORT_DAYS = int(os.environ.get("MEDIA_DIRECT_UPLOAD_ABORT_DAYS", "7"))
MEDIA_BILLING_HOOKS_ENABLED = os.environ.get("MEDIA_BILLING_HOOKS_ENABLED", "0").lower() in {"1", "true", "yes"}
MEDIA_BILLING_WEBHOOK_URL = os.environ.get("MEDIA_BILLING_WEBHOOK_URL", "")
MEDIA_BILLING_WEBHOOK_TOKEN = os.environ.get("MEDIA_BILLING_WEBHOOK_TOKEN", "")
MEDIA_BILLING_EXPORT_LIMIT = int(os.environ.get("MEDIA_BILLING_EXPORT_LIMIT", "500"))
RESTRICTED_DOCUMENT_NOTIFY_ON_REVIEW = os.environ.get("RESTRICTED_DOCUMENT_NOTIFY_ON_REVIEW", "1").lower() not in {"0", "false", "no"}
DOCUMENT_REVIEW_REMINDERS_ENABLED = os.environ.get("DOCUMENT_REVIEW_REMINDERS_ENABLED", "1").lower() not in {"0", "false", "no"}
DOCUMENT_REVIEW_REMINDER_WINDOW_DAYS = int(os.environ.get("DOCUMENT_REVIEW_REMINDER_WINDOW_DAYS", "14"))
DOCUMENT_REVIEW_REMINDER_EMAIL_ENABLED = os.environ.get("DOCUMENT_REVIEW_REMINDER_EMAIL_ENABLED", "0").lower() in {"1", "true", "yes"}
DOCUMENT_REVIEW_REMINDER_EMAIL_SUBJECT_PREFIX = os.environ.get("DOCUMENT_REVIEW_REMINDER_EMAIL_SUBJECT_PREFIX", "Document governance reminder")
MEDIA_DIRECT_UPLOAD_EVENT_WEBHOOK_ENABLED = os.environ.get("MEDIA_DIRECT_UPLOAD_EVENT_WEBHOOK_ENABLED", "0").lower() in {"1", "true", "yes"}
MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET = os.environ.get("MEDIA_DIRECT_UPLOAD_EVENT_SHARED_SECRET", "")
MEDIA_DIRECT_UPLOAD_AUTO_COMPLETE_ON_EVENT = os.environ.get("MEDIA_DIRECT_UPLOAD_AUTO_COMPLETE_ON_EVENT", "0").lower() in {"1", "true", "yes"}
MEDIA_DIRECT_UPLOAD_EVENT_STRICT_MATCH = os.environ.get("MEDIA_DIRECT_UPLOAD_EVENT_STRICT_MATCH", "1").lower() not in {"0", "false", "no"}
MEDIA_ANALYTICS_DEFAULT_DAYS = int(os.environ.get("MEDIA_ANALYTICS_DEFAULT_DAYS", "30"))
MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_ENABLED = os.environ.get("MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_ENABLED", "0").lower() in {"1", "true", "yes"}
MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_REQUIRED = os.environ.get("MEDIA_DIRECT_UPLOAD_EVENT_SIGNATURES_REQUIRED", "0").lower() in {"1", "true", "yes"}
MEDIA_DIRECT_UPLOAD_EVENT_HMAC_SECRET = os.environ.get("MEDIA_DIRECT_UPLOAD_EVENT_HMAC_SECRET", "")
MEDIA_DIRECT_UPLOAD_AWS_SNS_TOPIC_ARNS = os.environ.get("MEDIA_DIRECT_UPLOAD_AWS_SNS_TOPIC_ARNS", "")
MEDIA_DIRECT_UPLOAD_GCS_CHANNEL_TOKEN = os.environ.get("MEDIA_DIRECT_UPLOAD_GCS_CHANNEL_TOKEN", "")
MEDIA_DIRECT_UPLOAD_GCS_EVENTARC_SOURCES = os.environ.get("MEDIA_DIRECT_UPLOAD_GCS_EVENTARC_SOURCES", "")
MEDIA_DIRECT_UPLOAD_EVENT_REPLAY_ENABLED = os.environ.get("MEDIA_DIRECT_UPLOAD_EVENT_REPLAY_ENABLED", "1").lower() not in {"0", "false", "no"}
MEDIA_DIRECT_UPLOAD_EVENT_LOG_RETENTION_DAYS = int(os.environ.get("MEDIA_DIRECT_UPLOAD_EVENT_LOG_RETENTION_DAYS", "90"))
MEDIA_GOVERNANCE_SLA_DEFAULT_DAYS = int(os.environ.get("MEDIA_GOVERNANCE_SLA_DEFAULT_DAYS", "30"))
MEDIA_AUDIT_REPORT_EMAIL_ENABLED = os.environ.get("MEDIA_AUDIT_REPORT_EMAIL_ENABLED", "0").lower() in {"1", "true", "yes"}
MEDIA_AUDIT_REPORT_DELIVERY_EMAIL = os.environ.get("MEDIA_AUDIT_REPORT_DELIVERY_EMAIL", "")
MEDIA_AUDIT_REPORT_DELIVERY_PERIOD_DAYS = int(os.environ.get("MEDIA_AUDIT_REPORT_DELIVERY_PERIOD_DAYS", "30"))
MEDIA_CLOSEOUT_REQUIRE_PROVIDER_READY = os.environ.get("MEDIA_CLOSEOUT_REQUIRE_PROVIDER_READY", "0").lower() in {"1", "true", "yes"}
RESTRICTED_DOCUMENT_ACCESS_DEFAULT_DAYS = int(os.environ.get("RESTRICTED_DOCUMENT_ACCESS_DEFAULT_DAYS", "30"))

# P8 domain launch defaults. The platform can run in local/offline mode without
# DNS provider credentials; real DNS verification is attempted only when dnspython
# is installed or observed DNS values are supplied by an operator/checker.
DOMAIN_CNAME_TARGET = os.environ.get("DOMAIN_CNAME_TARGET", f"sites.{PLATFORM_BASE_DOMAIN}")
DOMAIN_TXT_RECORD_PREFIX = os.environ.get("DOMAIN_TXT_RECORD_PREFIX", "_hei-verify")
DOMAIN_VERIFICATION_ALLOW_OBSERVED_VALUES = os.environ.get("DOMAIN_VERIFICATION_ALLOW_OBSERVED_VALUES", "1").lower() not in {"0", "false", "no"}
DOMAIN_SSL_PROVIDER = os.environ.get("DOMAIN_SSL_PROVIDER", "platform_managed")

# P10 Part 1 manual SaaS billing/subscription defaults.
DEFAULT_SUBSCRIPTION_PLAN_CODE = os.environ.get("DEFAULT_SUBSCRIPTION_PLAN_CODE", "starter")
SUBSCRIPTION_GRACE_DAYS = int(os.environ.get("SUBSCRIPTION_GRACE_DAYS", "15"))
PLAN_LIMIT_ENFORCEMENT_MODE = os.environ.get("PLAN_LIMIT_ENFORCEMENT_MODE", "soft")

# P11 Part 1 onboarding/handoff foundation
SELF_SERVICE_TENANT_SIGNUP_ENABLED = os.environ.get("SELF_SERVICE_TENANT_SIGNUP_ENABLED", "0").lower() in {"1", "true", "yes"}
TENANT_ONBOARDING_REQUIRE_PLATFORM_REVIEW = os.environ.get("TENANT_ONBOARDING_REQUIRE_PLATFORM_REVIEW", "1").lower() not in {"0", "false", "no"}
TENANT_ONBOARDING_DEFAULT_WIZARD_PRESET = os.environ.get("TENANT_ONBOARDING_DEFAULT_WIZARD_PRESET", "state_university_complete")
TENANT_ONBOARDING_DEFAULT_DESIGN_PRESET = os.environ.get("TENANT_ONBOARDING_DEFAULT_DESIGN_PRESET", "university_classic")
TENANT_ACTIVATION_STATUS_TOKEN_SALT = os.environ.get("TENANT_ACTIVATION_STATUS_TOKEN_SALT", SECRET_KEY)
TENANT_ACTIVATION_REQUEST_WINDOW_DAYS = int(os.environ.get("TENANT_ACTIVATION_REQUEST_WINDOW_DAYS", "30"))
