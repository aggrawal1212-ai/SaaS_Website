# Next Part Context after P5 Part 3

Date: 2026-06-14  
Project: SaaS Website Builder / HEI SaaS Platform

## Latest completed part

P5 Part 3 — Academic and Student-Service Public Renderers.

Implemented specialized frontend renderers for:

- `about_institution`
- `program_page`
- `academic_calendar_page`
- `syllabus_page`
- `examination_page`
- `admission_page`
- `student_service_page`
- `library_page`
- `central_facility_page`
- `research_page`

Also updated the backend P5 rendering audit inventory and tests.

## Validation status

Passed:

```bash
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
make production-p5-public-rendering-check
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
cd apps/web && npx tsc --noEmit
```

Notes:

- The combined P4 + P2 + P3 command chain hit sandbox timeout when P3 started.
- `make production-p3-auth-check` passed when rerun separately.
- No migrations were required.

## Current public renderer inventory

After P5 Part 3:

- Default page types: 39
- Specialized frontend renderers: 23
- Generic fallback renderers: 16
- Recommended specialized-renderer gaps remaining: 15
- Missing public frontend route files: 0

Inventory file:

```text
docs/production_p5_public_rendering/P5_PART3_PUBLIC_RENDERING_INVENTORY_20260614.md
```

## Important rules to preserve

- Treat the latest patched working tree as source of truth.
- Continue in bounded packages.
- Do not seed catalogue/system data inside GET/read endpoints.
- Public endpoints must respect tenant status, `public_site_enabled`, and maintenance mode.
- Public renderers must not emit private/restricted document URLs.
- Keep incomplete `structured_content` safe through empty states.
- Keep the generic renderer as fallback for page types not yet specialized.

## Recommended next package

Start **P5 Part 4 — Public Utility, Listing, and Operations Renderers**.

Recommended page types:

1. `contact_page`
2. `download_page`
3. `notice_board_page`
4. `event_page`
5. `faq_page`
6. `gallery_page`
7. `organogram_page`
8. `policy_page`
9. `ordinance_page`
10. `timetable_page`

Recommended implementation approach:

- Extend `AcademicPageRenderer` only for the selected page types.
- Reuse shared helper components already present in `academic-page-renderers.tsx`.
- Keep page renderers defensive when arrays/files/links are missing.
- Update `SPECIALIZED_RENDERER_KEYS` and P5 audit tests.
- Regenerate inventory after implementation.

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

Do not run `npm audit fix` as part of renderer work. Treat dependency remediation as a separate bounded package.
