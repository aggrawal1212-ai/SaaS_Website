# P10 Part 1 — Billing / Plan Limits / Subscription Enforcement Foundation

## Status
Implemented from the latest P9 Part 4 source tree.

This slice implements the manual-first SaaS business layer that the production plan lists under pricing, subscription and SaaS operations. It is kept as **P10 Part 1** to preserve the continuation sequence from the previous closeout message.

## Main additions

### Backend
- Added subscription and manual billing models in `apps/api/apps/payments/models.py`:
  - `SubscriptionPlan`
  - `TenantSubscription`
  - `PlanLimitOverride`
  - `SubscriptionInvoice`
- Added migration:
  - `apps/api/apps/payments/migrations/0002_subscription_billing.py`
- Added default SaaS plan catalog:
  - `apps/api/apps/payments/subscription_catalog.py`
- Added subscription services in `apps/api/apps/payments/services.py`:
  - seed default plans
  - active/latest subscription lookup
  - tenant usage snapshot
  - plan-limit report
  - tenant billing overview
  - platform billing overview
  - assign manual subscription
  - create manual invoice
  - upsert plan-limit override
  - reusable soft plan-limit check helper
- Updated seed command so `seed_platform` also seeds default subscription plans.
- Added tenant and platform billing APIs in `apps/api/apps/payments/views.py` and `apps/api/apps/payments/urls.py`:
  - `GET /api/v1/billing/summary/`
  - `GET /api/v1/platform/billing/plans/`
  - `POST /api/v1/platform/billing/plans/`
  - `POST /api/v1/platform/billing/plans/seed-defaults/`
  - `GET /api/v1/platform/billing/tenants/`
  - `GET /api/v1/platform/billing/tenants/{tenant_slug}/`
  - `POST /api/v1/platform/billing/tenants/{tenant_slug}/subscriptions/`
  - `POST /api/v1/platform/billing/tenants/{tenant_slug}/invoices/`
  - `POST /api/v1/platform/billing/tenants/{tenant_slug}/limit-overrides/`
- Added RBAC permissions:
  - `billing.view`
  - `billing.manage`
- Added audit categorisation for billing/subscription operations.
- Added P10 closeout command:
  - `python manage.py p10_billing_check`
- Added local/CI script:
  - `infra/scripts/production_p10_billing_check.sh`
- Added Makefile target:
  - `production-p10-billing-check`

### Frontend
- Added platform billing API client:
  - `apps/web/src/lib/billing-admin.ts`
- Added platform billing dashboard:
  - `/dashboard/platform/billing`
- Added dashboard product UX entry for billing operations.

## Safety / design decisions
- P10 Part 1 is **manual-first**. It does not contact real payment gateways.
- Plan limits are **soft**. Usage is visible and can be reported as `near_limit` or `over_limit`, but existing tenant content is never deleted, hidden or blocked in this part.
- A reusable `check_plan_limit()` helper is included for future enforcement work, but no creation/update path is hard-blocked yet.
- Platform billing APIs are platform-staff-only.
- Tenant billing summary requires tenant RBAC permission `billing.view`.
- All subscription assignment, invoice creation and limit override actions are audit logged.

## Validation run in sandbox
The sandbox does not have full Django/Node dependencies, so full test execution is not available here. Source-level validation passed:

```bash
python -m py_compile \
  apps/api/apps/payments/models.py \
  apps/api/apps/payments/services.py \
  apps/api/apps/payments/serializers.py \
  apps/api/apps/payments/views.py \
  apps/api/apps/payments/urls.py \
  apps/api/apps/payments/subscription_catalog.py \
  apps/api/apps/payments/migrations/0002_subscription_billing.py \
  apps/api/apps/payments/management/commands/p10_billing_check.py \
  apps/api/apps/audit/services.py \
  apps/api/apps/rbac/catalog.py \
  apps/api/apps/core/management/commands/seed_platform.py \
  apps/api/tests/production_billing/test_p10_part1_billing_foundation.py
```

## Recommended local validation

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py migrate --settings=config.settings.test
python manage.py seed_platform --settings=config.settings.test
python manage.py test tests.production_billing.test_p10_part1_billing_foundation --settings=config.settings.test -v 2 --keepdb
python manage.py p10_billing_check --source-only --pretty --fail-on-blockers --settings=config.settings.test
```

```bash
cd apps/web
npx tsc --noEmit
```

## Next recommended slice
P10 Part 2 should add security/privacy hardening foundations from the production guide:
- security headers and CSP readiness report
- public debug/secret checks
- privacy inventory and retention/export surfaces
- rate-limit configuration visibility
- security closeout command/tests
