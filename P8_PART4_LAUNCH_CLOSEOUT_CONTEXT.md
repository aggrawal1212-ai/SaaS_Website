# P8 Part 4 — Launch Closeout Command and Local QA Context

## Source baseline

Started from `saas_website_source_20260615_p8_part3_public_operations.zip`, where P8 Part 1 domain management, P8 Part 2 domain-aware public URLs/SEO, and P8 Part 3 public-operations readiness were already present.

## Implemented in this part

P8 Part 4 adds a final read-only closeout layer for Phase P8. It does not change public launch behavior. It aggregates existing readiness sources into a command and script that can be used locally, in CI, or in staging before moving to Phase P9.

### Backend

Added:

```text
apps/api/apps/website_config/launch_closeout.py
```

The module provides:

```text
p8_source_readiness_payload()
p8_tenant_launch_report(tenant)
p8_launch_closeout_payload(...)
```

The closeout payload checks:

1. P8 source artifacts and expected endpoint names.
2. P8 domain-management backend and migration files.
3. P8 SEO/public URL files.
4. P8 public-operations endpoint wiring.
5. Frontend middleware, SEO route handlers, site settings, and launch-centre UI files.
6. P8 regression test files.
7. Launch/domain settings.
8. For active tenants: domain state, SEO status, public operations, and Launch Centre blockers.

Added the management command:

```text
python manage.py p8_launch_closeout_check
```

Useful command options:

```text
--tenant <slug>
--skip-tenant-data
--include-onboarding
--pretty
--output <path>
--fail-on-blockers
```

### Infra / local QA

Added:

```text
infra/scripts/production_p8_launch_check.sh
```

The script runs Django checks, migration drift check, Python compile checks, source-only P8 closeout, and optional tenant-specific closeout if `TENANT_SLUG` is provided.

Added Makefile targets:

```text
production-p7-media-check
production-p7-closeout-check
production-p8-launch-check
```

### Tests

Added:

```text
apps/api/tests/production_launch/test_p8_part4_launch_closeout.py
```

Covered:

1. Source readiness includes the new command and script.
2. Tenant closeout report includes domain, SEO, public operations, and launch-centre sections.
3. Full closeout payload aggregates active tenant reports.

## Changed / added files

```text
P8_PART4_LAUNCH_CLOSEOUT_CONTEXT.md
Makefile
infra/scripts/production_p8_launch_check.sh
apps/api/apps/website_config/launch_closeout.py
apps/api/apps/website_config/management/__init__.py
apps/api/apps/website_config/management/commands/__init__.py
apps/api/apps/website_config/management/commands/p8_launch_closeout_check.py
apps/api/tests/production_launch/test_p8_part4_launch_closeout.py
```

## Recommended local validation commands

From repository root:

```bash
bash infra/scripts/production_p8_launch_check.sh
```

For a specific tenant:

```bash
TENANT_SLUG=your-tenant-slug bash infra/scripts/production_p8_launch_check.sh
```

From `apps/api`:

```bash
python manage.py check --settings=config.settings.test
python manage.py test tests.production_launch.test_p8_part4_launch_closeout --settings=config.settings.test -v 2 --keepdb
python manage.py p8_launch_closeout_check --pretty --settings=config.settings.test
python manage.py p8_launch_closeout_check --tenant your-tenant-slug --pretty --fail-on-blockers --settings=config.settings.test
```

From `apps/web`:

```bash
npx tsc --noEmit
```

## Suggested next slice

P8 appears closeout-ready after local validation. The next recommended production phase is **P9 Part 1 — Observability Foundation**:

1. Structured application logging conventions.
2. Request/correlation ID propagation.
3. Tenant-aware error/event payloads.
4. Basic health/metrics endpoints.
5. Operational dashboard source payload for API latency, errors, jobs, and storage health.
