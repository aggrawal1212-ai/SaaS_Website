# L0 Part 1 — Local Flow Stabilization and UI Scope Correction

Date: 2026-06-16
Source of truth used: `saas_website_source_20260616_p12_part4_release_evidence.zip`

## Objective

Stabilize the local-first SaaS Website Builder flow before any deployment/provider work continues. This part focuses on the visible navigation and scope problems that were blocking a clean local journey from platform superuser to institution master admin.

## Product scope enforced in this patch

The project remains an HEI SaaS Website Builder at this stage, not a full ERP. The tenant master-admin dashboard now emphasizes website-building work: Start Website, branding, homepage, pages, navigation/footer, notices/public content, documents/gallery/media, disclosures, sub-admin assigned access, and launch readiness.

Full ERP-style modules remain future/not enabled in the local flow. Admissions is treated as public information only: admission notices, dates, brochure/document links, external admission URL and contact information. This patch does not implement full Admission Management, Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance or Inventory.

## What changed

1. Added a `/dashboard/media` page.
   - The new media hub links to Document Library and Gallery management.
   - It shows the tenant public document/gallery routes when an institution context exists.
   - It explains the local workflow: upload once, publish deliberately, keep admissions informational.

2. Split platform and tenant dashboard behavior.
   - A platform staff/superuser account without tenant context now sees only platform operations.
   - Tenant website-builder cards are hidden unless an institution context exists.
   - A non-platform user without tenant context now receives a clear “institution context missing” screen instead of broken tenant links.

3. Hid platform-only screens from tenant users.
   - Platform tenant onboarding, support, billing and security pages are wrapped with a frontend route-scope guard.
   - Tenant users receive a clear platform-only message rather than seeing links that fail later.

4. Guarded tenant-only module configuration.
   - `/dashboard/modules` now requires an institution context.

5. Labelled and blocked future ERP modules in the tenant module UI.
   - Future ERP modules are visibly marked “Future / not enabled”.
   - Future modules cannot be enabled from the local module configuration screen.
   - Admissions is labelled as future Admission Management, with users directed to informational public website content instead.

6. Replaced full Admission Management and Exam Management dashboard pages with future-module notices.
   - `/dashboard/admissions` now explains that admissions is informational only in this phase.
   - `/dashboard/exams` now explains that exam management is out of scope for the website-builder completion phase.

7. Kept read/report endpoints read-only.
   - Removed tenant-module backfill from read-side module list and summary paths.
   - Tenant-module provisioning now happens through explicit seed, onboarding and write flows.
   - Existing local/demo setup is still able to provision tenant module rows intentionally.

8. Added missing local-first documentation.
   - `README.md`
   - `docs/LOCAL_TESTING_GUIDE.md`
   - `docs/MASTER_ADMIN_USER_FLOW.md`
   - `docs/FINAL_PROJECT_AUDIT_AND_MISSING_PIECES.md`

## Changed files

- `README.md`
- `docs/LOCAL_TESTING_GUIDE.md`
- `docs/MASTER_ADMIN_USER_FLOW.md`
- `docs/FINAL_PROJECT_AUDIT_AND_MISSING_PIECES.md`
- `L0_PART1_LOCAL_FLOW_STABILIZATION_CONTEXT.md`
- `apps/web/src/components/RouteScopeGuard.tsx`
- `apps/web/src/components/FutureModuleNotice.tsx`
- `apps/web/src/components/StatusBadge.tsx`
- `apps/web/src/lib/product-ux.ts`
- `apps/web/src/app/dashboard/dashboard-client.tsx`
- `apps/web/src/app/dashboard/media/page.tsx`
- `apps/web/src/app/dashboard/media/media-dashboard-client.tsx`
- `apps/web/src/app/dashboard/platform/tenants/page.tsx`
- `apps/web/src/app/dashboard/platform/support/page.tsx`
- `apps/web/src/app/dashboard/platform/billing/page.tsx`
- `apps/web/src/app/dashboard/platform/security/page.tsx`
- `apps/web/src/app/dashboard/modules/page.tsx`
- `apps/web/src/app/dashboard/modules/module-configuration-client.tsx`
- `apps/web/src/app/dashboard/admissions/page.tsx`
- `apps/web/src/app/dashboard/exams/page.tsx`
- `apps/api/apps/modules/services.py`
- `apps/api/apps/modules/views.py`
- `apps/api/apps/core/management/commands/seed_platform.py`
- `apps/api/apps/core/management/commands/seed_demo_local.py`
- `apps/api/apps/tenants/serializers.py`
- `apps/api/tests/modules/test_module_admin_api.py`

## Validation performed

Frontend:

```bash
cd apps/web
npm ci
npm run typecheck
```

Result: passed after updating `StatusBadge` to support both existing call styles: `value=` and `status=`.

Backend checks:

```bash
cd apps/api
python -m pip install -q -r requirements/local.txt
python manage.py check --settings=config.settings.test
python -m py_compile apps/modules/services.py apps/modules/views.py apps/core/management/commands/seed_platform.py apps/core/management/commands/seed_demo_local.py apps/tenants/serializers.py tests/modules/test_module_admin_api.py
```

Result: passed.

Targeted backend tests:

```bash
cd apps/api
python manage.py test tests.modules tests.local_qa.test_readiness_read_only tests.production_onboarding.test_p11_part1_onboarding_activation --settings=config.settings.test -v 2 --keepdb
```

Result: passed. The module-admin tests were updated to assert the corrected behavior: read/list endpoints do not auto-provision tenant modules.

## Validation not performed

- Full test suite was not run.
- Docker Compose browser/manual QA was not run in this sandbox.
- Actual UI click-through from platform superuser to institution master admin was not performed in a browser.

These should be done locally before starting L0 Part 2.

## Exact local commands to run

From repository root:

```bash
copy .env.example .env
```

If using PowerShell and the file already exists, skip or replace deliberately.

Start local infrastructure:

```bash
docker compose up -d --build db redis
```

Run backend setup:

```bash
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py createsuperuser --email admin@example.com --full_name "Platform Admin"
```

Start the app:

```bash
docker compose up -d --build api web
```

Optional demo seed:

```bash
docker compose run --rm api python manage.py seed_demo_local
```

Frontend verification:

```bash
cd apps/web
npm ci
npm run typecheck
```

Backend verification:

```bash
cd apps/api
python -m pip install -r requirements/local.txt
python manage.py check --settings=config.settings.test
python manage.py test tests.modules tests.local_qa.test_readiness_read_only tests.production_onboarding.test_p11_part1_onboarding_activation --settings=config.settings.test -v 2 --keepdb
```

Manual smoke path:

1. Open `http://localhost:3000/auth/login`.
2. Log in as platform superuser.
3. Open `/dashboard` and confirm only platform operations are shown.
4. Open `/dashboard/platform/tenants` and create or review institution onboarding.
5. Log in as the institution master admin.
6. Open `/dashboard` and confirm website-builder cards are shown, not platform-only cards.
7. Open `/dashboard/media` and confirm it links to documents and gallery.
8. Open `/dashboard/modules` and confirm ERP-style modules are marked future/not enabled.
9. Open `/dashboard/admissions` and confirm it is informational only.
10. Open the public tenant slug and verify public routes after content is created.

## Next recommended phase

Proceed to L0 Part 2 — Fresh local setup reliability only after this patch is applied and locally smoke-tested. L0 Part 2 should verify Docker service names, make first-run seeding explicit, and add a smoke check proving required platform catalog records exist after `seed_platform`.
