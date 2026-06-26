# Production Environment Checklist

This checklist is the operational companion to `python manage.py p10_production_closeout_check`. It is intentionally stricter than the local development defaults. Local development may keep insecure values such as `localhost`, local media storage, and disabled HTTPS redirects; staging and production must not.

## Required deployment metadata

Set these before every staging or production run:

```env
DEPLOYMENT_ENVIRONMENT=production
DEPLOYMENT_RELEASE_ID=2026-06-16.1
PRODUCTION_READINESS_STRICT=1
```

`DEPLOYMENT_RELEASE_ID` should match the Git tag, CI build number, or deployment artifact version. Support notes, rollback notes, and incident reports should reference the same value.

## Django and network

Use exact values, not wildcards:

```env
DJANGO_SECRET_KEY=<unique-long-secret>
DJANGO_ALLOWED_HOSTS=api.example.edu,admin.example.edu
CORS_ALLOWED_ORIGINS=https://app.example.edu,https://admin.example.edu
CSRF_TRUSTED_ORIGINS=https://app.example.edu,https://admin.example.edu
FRONTEND_BASE_URL=https://app.example.edu
PLATFORM_BASE_DOMAIN=example.edu
```

Expected state:

- `DEBUG=False`.
- No wildcard `DJANGO_ALLOWED_HOSTS=*`.
- All CORS and CSRF origins use HTTPS.
- `FRONTEND_BASE_URL` uses HTTPS and points to the production frontend.
- `PLATFORM_BASE_DOMAIN` matches the DNS zone used for tenant fallback domains.

## Transport security and cookies

Behind the final HTTPS proxy, enable:

```env
SECURE_SSL_REDIRECT=1
SECURE_HSTS_SECONDS=31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS=1
SECURE_HSTS_PRELOAD=0
SESSION_COOKIE_SECURE=1
CSRF_COOKIE_SECURE=1
SESSION_COOKIE_SAMESITE=Lax
CSRF_COOKIE_SAMESITE=Lax
X_FRAME_OPTIONS=DENY
```

Enable HSTS preload only after domain and subdomain HTTPS coverage has been verified.

## Database, Redis, and workers

Use managed services or equivalent hardened infrastructure:

```env
POSTGRES_DB=<production-db-name>
POSTGRES_USER=<least-privileged-user>
POSTGRES_PASSWORD=<strong-secret>
POSTGRES_HOST=<managed-postgres-host>
POSTGRES_PORT=5432
REDIS_URL=rediss://<managed-redis-host>:6379/0
```

Operational requirements:

- Daily database backups with restore test evidence.
- Redis persistence/HA according to deployment provider capability.
- Celery workers and beat scheduler deployed separately from the web container.
- Worker logs visible in the same operational observability surface as API logs.

## Media storage

Container-local media storage is not acceptable for production. Configure a durable backend:

```env
MEDIA_STORAGE_BACKEND=s3
MEDIA_S3_BUCKET=<bucket>
MEDIA_S3_REGION=<region>
MEDIA_CDN_BASE_URL=https://cdn.example.edu
MEDIA_DIRECT_UPLOADS_ENABLED=1
MEDIA_DIRECT_UPLOAD_REQUIRE_OBJECT_EXISTS=1
MEDIA_DIRECT_UPLOAD_REQUIRE_CLEAN_SCAN=1
```

Equivalent GCS settings are acceptable when the deployment provider uses Google Cloud Storage.

## Privacy and pseudonymous identifiers

Use separate salts. Do not reuse `DJANGO_SECRET_KEY`.

```env
PUBLIC_ANALYTICS_IP_HASH_SALT=<analytics-specific-secret>
PRIVACY_IDENTIFIER_HASH_SALT=<privacy-request-specific-secret>
PRIVACY_STORE_REQUESTER_EMAIL=0
AUDIT_LOG_RETENTION_DAYS=365
```

Only enable raw requester email storage when a documented institutional policy requires it.

## Security monitoring

Recommended launch state:

```env
SECURITY_HEADERS_ENABLED=1
SECURITY_CSP_REPORTS_ENABLED=1
SECURITY_CSP_REPORT_ONLY=0
SECURITY_CSP_NEW_REPORT_BLOCK_THRESHOLD=50
SECURITY_DEPENDENCY_SCAN_EXECUTE_ENABLED=1
OBSERVABILITY_ENABLED=1
OBSERVABILITY_RECORD_API_REQUESTS=1
PUBLIC_ANALYTICS_ENABLED=1
SUPPORT_IMPERSONATION_ENABLED=0
```

Dependency scanning execution can remain disabled locally. CI/staging should enable it after `pip-audit` and `npm` are installed.

## Final commands

Run from repository root:

```bash
make production-p10-final-closeout-check
```

For a strict, tenant-specific release gate:

```bash
cd apps/api
python manage.py p10_production_closeout_check --tenant <tenant-slug> --strict --pretty --fail-on-blockers --settings=config.settings.production
```
