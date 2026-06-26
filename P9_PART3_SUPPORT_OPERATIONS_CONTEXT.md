# P9 Part 3 — Audit and Support Operations Foundation

## Source baseline

This part continues from `saas_website_source_20260615_p9_part2_public_analytics.zip`.

P8 Part 1–4 and P9 Part 1–2 context files are retained in the repository root. P9 Part 3 extends the existing `apps.observability` app instead of creating a second operations app, so tenant health, public analytics, support operations and platform support views remain in one operations surface.

## Implemented scope

### Backend

Added platform support operations primitives:

- `SupportNote`
  - Tenant-scoped platform support notes.
  - Note type, priority, status, pinning, follow-up date, closed date and metadata.
  - Intended for support handover, domain/launch/media incident tracking and customer support context.

- `SupportAccessGrant`
  - Auditable support access request/grant record.
  - Stores requester, approver, revoker, scope, reason, start/expiry and status.
  - Does **not** enable impersonation. `SUPPORT_IMPERSONATION_ENABLED` remains disabled by default.

Added migration:

- `apps/api/apps/observability/migrations/0003_support_operations.py`

Added platform support services:

- `platform_support_overview`
- `support_tenant_detail`
- `support_tenant_summary`
- `support_notes_payload`
- `create_support_note`
- `update_support_note`
- `support_access_grants_payload`
- `create_support_access_grant`
- `update_support_access_grant`

Added platform support API endpoints:

- `GET /api/v1/platform/support/tenants/`
- `GET /api/v1/platform/support/tenants/{tenant_slug}/`
- `GET /api/v1/platform/support/tenants/{tenant_slug}/notes/`
- `POST /api/v1/platform/support/tenants/{tenant_slug}/notes/`
- `PATCH /api/v1/platform/support/notes/{note_id}/`
- `GET /api/v1/platform/support/tenants/{tenant_slug}/access-grants/`
- `POST /api/v1/platform/support/tenants/{tenant_slug}/access-grants/`
- `PATCH /api/v1/platform/support/access-grants/{grant_id}/`

All platform support endpoints use `IsPlatformStaff`.

### Audit

Added support audit category:

- `support.*`

Added support actions into audit risk classification:

- `support.access_grant.*` => critical
- `support.note.*` => high

Support note and access-grant create/update actions write audit logs with before/after snapshots.

Added read-only audit retention policy report:

- `GET /api/v1/audit-logs/retention/`

The report exposes append-only policy, configured retention windows, old-record counts and recommendations. No deletion job is added because audit logs are append-only and should be cold-archived before any deletion workflow is introduced.

### Settings

Added defaults:

- `AUDIT_LOG_RETENTION_DAYS=365`
- `AUDIT_LOG_EXPORT_RETENTION_DAYS=90`
- `AUDIT_LOG_AUTOMATIC_DELETION_ENABLED=0`
- `SUPPORT_ACCESS_DEFAULT_HOURS=4`
- `SUPPORT_ACCESS_MAX_HOURS=24`
- `SUPPORT_IMPERSONATION_ENABLED=0`

### Frontend

Added support admin client:

- `apps/web/src/lib/support-admin.ts`

Added platform support dashboard:

- `/dashboard/platform/support`

The screen shows:

- institution health status and score
- open support notes
- critical notes
- tenant storage usage
- last admin login
- active admins
- recent errors
- support access records
- support note creation
- auditable support-access request creation

Updated audit frontend to read the new retention policy endpoint and show a retention-policy card in the Activity Log sidebar.

Updated product UX advanced route list with Support Operations.

### Closeout/source readiness

Updated `p9_observability_check` to Part 3 and added readiness checks for support operation files, migration, tests and frontend route.

## Validation performed in sandbox

The sandbox has no Django or node dependencies installed, so full Django and TypeScript validation cannot be executed here. Static Python compilation was run:

```bash
python -m py_compile \
  apps/api/apps/observability/models.py \
  apps/api/apps/observability/services.py \
  apps/api/apps/observability/views.py \
  apps/api/apps/observability/urls.py \
  apps/api/apps/observability/serializers.py \
  apps/api/apps/observability/migrations/0003_support_operations.py \
  apps/api/apps/observability/management/commands/p9_observability_check.py \
  apps/api/apps/audit/services.py \
  apps/api/apps/audit/views.py \
  apps/api/apps/audit/urls.py \
  apps/api/tests/production_observability/test_p9_part3_support_operations.py
```

This passed.

`python manage.py check --settings=config.settings.test` cannot run in this sandbox because `django` is not installed.

## Recommended local commands

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.production_observability.test_p9_part3_support_operations --settings=config.settings.test -v 2 --keepdb
python manage.py test tests.production_observability --settings=config.settings.test -v 2 --keepdb
python manage.py p9_observability_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

```bash
cd apps/web
npx tsc --noEmit
```

## Next recommended slice

P9 Part 4 should close out observability/support operations by adding:

1. alert lifecycle actions for acknowledge/resolve,
2. error-event resolve/ignore actions,
3. platform support dashboard filters/search,
4. operational export/report command,
5. final P9 closeout command and script.
