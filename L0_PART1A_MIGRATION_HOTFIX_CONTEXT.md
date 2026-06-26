# L0 Part 1A — Migration Warning Hotfix Context

Date: 2026-06-16

## Reason for this hotfix

During local Docker setup, `python manage.py migrate` completed but Django warned that the `documents` and `tenants` apps had model-state changes not reflected in migration files.

This was not caused by a failed migration. It was a missing migration-state cleanup already present in the uploaded source line, exposed during fresh local setup.

## Scope

This hotfix adds only migration files. It does not change runtime model code, API logic, frontend behavior, deployment settings, or production configuration.

## Files added

1. `apps/api/apps/documents/migrations/0012_rename_documents_c_tenant__8d0880_idx_documents_c_tenant__52490e_idx_and_more.py`
2. `apps/api/apps/tenants/migrations/0005_alter_tenantdomain_domain_type.py`

## What changed

### documents

Adds a migration that aligns the current `documents` model state with migration history by:

- renaming auto-generated indexes to the current Django-generated state names;
- recording the current `DocumentLifecycleEvent.event_type` choices.

### tenants

Adds a migration that aligns `TenantDomain.domain_type` with the current model definition.

## Validation performed in sandbox

From `apps/api`:

```bash
python manage.py migrate --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py check --settings=config.settings.test
python manage.py test tests.modules tests.local_qa.test_readiness_read_only tests.production_onboarding.test_p11_part1_onboarding_activation --settings=config.settings.test -v 2 --keepdb
```

Results:

- migrations applied successfully on a fresh test database;
- `makemigrations --check --dry-run` returned `No changes detected`;
- Django system check returned no issues;
- targeted tests passed: 15 tests.

## Local command sequence after applying this patch

Continue from the project root:

```cmd
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py createsuperuser --email admin@example.com --full_name "Platform Admin"
docker compose up -d --build api web
```

If `createsuperuser` says the user already exists, skip that command and continue with `docker compose up -d --build api web`.

## Next phase

After this hotfix is locally confirmed, continue with L0 Part 2: fresh local setup reliability.
