# P12 staging smoke fixture manifest

This directory documents the deterministic smoke dataset used for local and staging browser E2E checks.

The actual database records are created by:

```bash
cd apps/api
python manage.py seed_staging_smoke_data --pretty --settings=config.settings.local_sqlite
```

The command deliberately reuses `seed_demo_local` instead of maintaining a second independent fixture loader. That keeps public pages, notices, documents, disclosures, onboarding status, and demo credentials aligned with the browser smoke specifications.

Default smoke credentials for local/staging-only use:

```text
demo-admin@example.com / Demo@12345
```

Do not enable these credentials in production.
