# P11 Part 3 — Self-service Activation Request Intake Context

## Scope completed

Implemented the pre-tenant self-service institution activation intake workflow. This part intentionally does not create tenants, users, passwords, subscriptions, or public websites automatically. It captures requests, gives the requester a reference + one-time lookup token, and lets platform staff review, approve, reject, shortlist, mark duplicate/spam, or link the request to an existing tenant created through the normal platform onboarding flow.

## Backend additions

- Added `TenantActivationRequest` model in `apps/api/apps/tenants/models.py`.
- Added migration `apps/api/apps/tenants/migrations/0004_activation_request.py`.
- Added activation request services in `apps/api/apps/tenants/onboarding.py`:
  - `create_activation_request()`
  - `get_activation_request_public_status()`
  - `platform_activation_request_overview()`
  - `update_activation_request_lifecycle()`
  - `activation_request_intake_summary()`
- Added serializers:
  - `TenantActivationRequestCreateSerializer`
  - `TenantActivationRequestStatusLookupSerializer`
  - `TenantActivationRequestActionSerializer`
- Added public APIs:
  - `GET /api/v1/public/onboarding/activation-requests/config/`
  - `POST /api/v1/public/onboarding/activation-requests/`
  - `GET /api/v1/public/onboarding/activation-requests/{public_reference}/status/?token=...`
- Added platform APIs:
  - `GET /api/v1/platform/tenants/activation-requests/`
  - `GET /api/v1/platform/tenants/activation-requests/{request_id}/`
  - `POST /api/v1/platform/tenants/activation-requests/{request_id}/action/`

## Security/privacy behavior

- Self-service intake is controlled by `SELF_SERVICE_TENANT_SIGNUP_ENABLED` and remains disabled by default in `.env.example`.
- Public intake returns a lookup token once; only its salted hash is stored.
- Public status lookup requires both request reference and lookup token.
- Email, IP, and user-agent hashes use configured salts; raw contact email is retained because the platform team needs it for onboarding follow-up.
- A honeypot field accepts bot-like submissions without creating a record.
- Platform review actions are platform-staff-only.
- No read endpoint mutates tenant, onboarding, billing, or website state.

## Frontend additions

- Added public request page:
  - `/activation-request`
- Added public client helpers:
  - `apps/web/src/lib/activation-request.ts`
- Updated platform tenant dashboard:
  - Shows self-service activation request summary and recent requests.
  - Supports review, shortlist, approve, and reject actions.
- Added homepage link to the request page.

## Tests added

- `apps/api/tests/production_onboarding/test_p11_part3_activation_requests.py`

Coverage includes:

- Public request creation does not create a tenant.
- Public status lookup requires the correct token.
- Platform review and link-to-tenant flow.
- Platform activation request APIs.
- Honeypot submissions do not persist records.

## Validation run in sandbox

```bash
python -m py_compile \
  apps/api/config/settings/base.py \
  apps/api/apps/tenants/models.py \
  apps/api/apps/tenants/onboarding.py \
  apps/api/apps/tenants/serializers.py \
  apps/api/apps/tenants/views.py \
  apps/api/apps/tenants/urls.py \
  apps/api/apps/tenants/migrations/0004_activation_request.py \
  apps/api/apps/tenants/management/commands/p11_onboarding_check.py \
  apps/api/tests/production_onboarding/test_p11_part3_activation_requests.py

python -m compileall -q apps/api/apps/tenants apps/api/tests/production_onboarding/test_p11_part3_activation_requests.py
```

Both passed.

## Recommended local validation

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py migrate --settings=config.settings.test
python manage.py test tests.production_onboarding.test_p11_part3_activation_requests --settings=config.settings.test -v 2 --keepdb
python manage.py test tests.production_onboarding --settings=config.settings.test -v 2 --keepdb
python manage.py p11_onboarding_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

Frontend:

```bash
cd apps/web
npx tsc --noEmit
```

## Next recommended slice

P11 Part 4 should move into the actual Phase P11 deployment architecture track: deployment-provider manifests and CI/CD pipeline scaffolding. Recommended scope: Docker production compose/profile, Cloud Run/Fly/Render-ready manifests or generic container deployment templates, GitHub Actions CI workflow, migration gate, frontend build gate, and rollback runbook.
