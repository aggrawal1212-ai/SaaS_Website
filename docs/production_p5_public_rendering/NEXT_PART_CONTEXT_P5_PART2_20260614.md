# Next Part Context after P5 Part 2

Date: 2026-06-14  
Project: SaaS Website Builder / HEI SaaS Platform

## Latest completed part

P5 Part 2 — Statutory and Compliance Public Renderers.

Implemented specialized frontend public renderers for:

- `ugc_public_self_disclosure`
- `disclosure_page`
- `iqac_page`
- `naac_page`
- `nirf_page`
- `aishe_page`
- `rti_page`
- `grievance_page`
- `committee_page`

Also updated the public rendering audit inventory and tests so these keys are counted as specialized renderers.

## Validation status

Passed:

```bash
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
make production-p5-public-rendering-check
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
cd apps/web && npm ci && npx tsc --noEmit
```

Notes:

- The first combined P4 + P2 + P3 command chain hit the sandbox timeout at the start of P3.
- `make production-p3-auth-check` passed when rerun alone.
- `npm ci` reported 2 moderate dependency vulnerabilities. No dependency changes were made in P5 Part 2.

## Current public renderer inventory

After P5 Part 2:

- Default page types: 39
- Specialized frontend renderers: 13
- Generic fallback renderers: 26
- Recommended specialized-renderer gaps remaining: 25
- Missing public frontend route files: 0

Inventory file:

```text
docs/production_p5_public_rendering/P5_PART2_PUBLIC_RENDERING_INVENTORY_20260614.md
```

## Important rules to preserve

- Treat the latest patched working tree as source of truth.
- Continue in bounded parts; do not combine P5 template work with P6/P7/P8.
- Do not seed catalogue/system data inside GET/read endpoints.
- Public endpoints must respect tenant status, `public_site_enabled`, and maintenance mode.
- Public renderers must not emit private/restricted document URLs.
- Frontend renderers should remain resilient to incomplete `structured_content`.
- Keep the generic renderer as fallback for page types not yet specialized.

## Recommended next package

Start **P5 Part 3 — Academic and Student-Service Public Renderers**.

Keep this bounded to another logical template group. Recommended page types:

1. `about_institution`
2. `program_page`
3. `academic_calendar_page`
4. `syllabus_page`
5. `examination_page`
6. `admission_page`
7. `student_service_page`
8. `library_page`
9. `central_facility_page`
10. `research_page`

Recommended implementation approach:

- Extend `AcademicPageRenderer` in `apps/web/src/app/[tenantSlug]/pages/[slug]/academic-page-renderers.tsx`.
- Reuse existing helpers (`Section`, `DetailItem`, `RecordGrid`, `RepeaterCards`, `DocumentCards`, `EmptyState`).
- Add additional helper components only where they reduce duplication.
- Update `SPECIALIZED_RENDERER_KEYS` in `apps/api/apps/public_site/rendering_audit.py`.
- Update `tests/production_public_rendering/test_public_rendering_audit.py` to assert the new renderer keys.
- Generate a new inventory file after implementation.

Suggested validation:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
cd ../..
make production-p5-public-rendering-check
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
cd apps/web
npx tsc --noEmit
```

Do not run `npm audit fix` inside the bounded renderer package unless dependency remediation is explicitly selected as a separate package.
