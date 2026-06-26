# L5 Part 1 — Public Website Final Local Smoke Context

Date: 2026-06-17
Base source: `saas_website_source_20260617_l4_part2_disclosures_contact.zip`
Latest completed phase after this patch: **L5 Part 1 — Public website final local smoke**

## Scope of this patch

This patch focused on local public-site smoke readiness for the HEI SaaS Website Builder. It did not add deployment/provider work and did not expand ERP modules.

Implemented/fixed:

1. Demo seed now publishes an informational `admissions` public page.
2. Demo seed now publishes an admission notice for public notice filtering and search validation.
3. Demo public navigation now uses `/demo/contact` instead of stale `#contact`.
4. Public header link normalization now maps stale `#contact` and `/contact` navigation items to `/{tenantSlug}/contact`.
5. Public `/[tenantSlug]/admissions` no longer blindly redirects. It renders the published admissions page when available and otherwise shows a useful public fallback with links to admission notices, documents and contact.
6. Public `/[tenantSlug]/search` now uses the compact public header for visual consistency.
7. Public sitemap/SEO status now includes Contact and the Admissions shortcut when the admissions page is published.
8. `smoke_local` now checks the wider public route set: homepage, page index, page detail, admissions, notices, admission notices, documents, gallery, contact, disclosures, search, robots.txt and sitemap.xml.
9. Added targeted backend regression tests for seeded demo public-site smoke.
10. Updated local testing and master-admin flow documentation.

## Scope deliberately not implemented

- No applicant accounts.
- No application form workflow.
- No merit-list engine.
- No verification/counselling/payment workflow.
- No full Admission ERP.
- No Student ERP, Faculty ERP, LMS, Hostel, Library, Exam Management, Attendance, Placement, Alumni, Grievance or Inventory expansion.
- No deployment/provider/P13 work.

## Changed files

```text
L5_PART1_LOCAL_PUBLIC_SITE_SMOKE_CONTEXT.md
apps/api/apps/core/management/commands/seed_demo_local.py
apps/api/apps/core/management/commands/smoke_local.py
apps/api/apps/public_site/seo.py
apps/api/tests/public_site/test_l5_public_site_smoke.py
apps/web/src/app/[tenantSlug]/admissions/page.tsx
apps/web/src/app/[tenantSlug]/search/page.tsx
apps/web/src/components/public-site/PublicSiteHeader.tsx
docs/LOCAL_TESTING_GUIDE.md
docs/MASTER_ADMIN_USER_FLOW.md
```

## Validation performed in sandbox

Passed:

```text
python -m py_compile apps/api/apps/core/management/commands/seed_demo_local.py apps/api/apps/core/management/commands/smoke_local.py apps/api/apps/public_site/seo.py apps/api/tests/public_site/test_l5_public_site_smoke.py
cd apps/web && npm run typecheck
```

Attempted but not fully completed in sandbox:

```text
cd apps/web && npm run build
```

The Next.js build reached the successful compilation stage, then the sandbox timed out during the later TypeScript/static build phase. Treat this as not fully passed until local Docker verification is run.

Not run in sandbox:

```text
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.public_site.test_l5_public_site_smoke --settings=config.settings.test -v 2 --keepdb
docker compose run --rm api python manage.py smoke_local --fail-fast
```

Reason: this sandbox did not have the project Django environment or Docker available. Run these locally using the commands below.

## Exact local commands to run

From `D:\SaaS_Website` after extracting the latest full source ZIP:

```cmd
copy .env.example .env
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py seed_demo_local
docker compose run --rm api python manage.py verify_local_setup --include-demo
docker compose run --rm api python manage.py smoke_local --fail-fast
docker compose up -d --build api web
docker compose ps
```

If `.env` already exists and your local setup is working, do not overwrite it unless intentionally resetting local settings.

Targeted validation:

```cmd
docker compose run --rm api python manage.py test tests.public_site.test_l5_public_site_smoke --settings=config.settings.test -v 2 --keepdb
docker compose run --rm api python manage.py check --settings=config.settings.test
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
docker compose run --rm web npm run typecheck
```

Manual demo public routes:

```text
http://localhost:3000/demo
http://localhost:3000/demo/pages
http://localhost:3000/demo/pages/about
http://localhost:3000/demo/pages/admissions
http://localhost:3000/demo/admissions
http://localhost:3000/demo/notices
http://localhost:3000/demo/notices?notice_type=admission
http://localhost:3000/demo/documents
http://localhost:3000/demo/gallery
http://localhost:3000/demo/contact
http://localhost:3000/demo/disclosures
http://localhost:3000/demo/search?q=Demo
http://localhost:3000/demo/robots.txt
http://localhost:3000/demo/sitemap.xml
```

Manual new-institution path:

1. Login as platform superuser at `http://localhost:3000/auth/login`.
2. Open `/dashboard/platform/tenants`.
3. Create one institution with a unique slug and master-admin account.
4. Logout and login as that master admin.
5. Open `/dashboard/website/setup`, generate Preview, then Apply.
6. Publish one page, one notice, one public document, one gallery item, admissions information, contact information and one disclosure item where applicable.
7. Open the same public route list using the new institution slug.

## Notes for L5 Part 2

Start L5 Part 2 only after this patch is applied locally and the user reports any remaining local bug/error output. L5 Part 2 should be bug-fix closeout only: broken links, unexpected empty/error states, seed/demo reliability, docs/command mismatch, and public UI clarity. Do not resume deployment/provider work yet.
