# P5 Part 2 Report — Statutory and Compliance Public Renderers

Date: 2026-06-14  
Project: SaaS Website Builder / HEI SaaS Platform

## Scope

This bounded package continues Phase P5 after the public rendering audit. It adds purpose-built public page renderers for the first statutory and compliance page group without changing backend data models or public route contracts.

## Implemented

### Frontend public renderers

Added specialized renderers for these page types:

- `ugc_public_self_disclosure`
- `disclosure_page`
- `iqac_page`
- `naac_page`
- `nirf_page`
- `aishe_page`
- `rti_page`
- `grievance_page`
- `committee_page`

The generic structured page renderer remains as the safe fallback for all page types that do not yet have a specialized renderer.

### Public-page UX improvements

The new statutory/compliance renderers include:

- semantic section layout with clear headings;
- overview/body blocks;
- document cards that only render linked public URLs supplied by the public API;
- committee/member cards;
- complaint/application/link cards;
- empty-state guidance for missing documents, members, links, and overview text;
- conservative link handling through the existing `safeHref` and `publicAssetUrl` helpers.

### Rendering inventory update

Updated the public rendering audit metadata so the new statutory/compliance renderer keys are counted as specialized frontend renderers.

Current inventory after this part:

- Default page types: 39
- Specialized frontend renderers: 13
- Generic fallback renderers: 26
- Recommended specialized-renderer gaps remaining: 25
- Missing public frontend route files: 0

Generated inventory:

- `docs/production_p5_public_rendering/P5_PART2_PUBLIC_RENDERING_INVENTORY_20260614.md`

### Tests updated

Updated the public rendering audit test to assert that the statutory/compliance keys are now recognized as specialized renderers and are no longer counted as renderer gaps.

## Files changed

- `apps/web/src/app/[tenantSlug]/pages/[slug]/academic-page-renderers.tsx`
- `apps/api/apps/public_site/rendering_audit.py`
- `apps/api/tests/production_public_rendering/test_public_rendering_audit.py`
- `docs/production_p5_public_rendering/P5_PART2_PUBLIC_RENDERING_INVENTORY_20260614.md`
- `docs/production_p5_public_rendering/P5_PART2_STATUTORY_COMPLIANCE_RENDERERS_REPORT_20260614.md`
- `docs/production_p5_public_rendering/NEXT_PART_CONTEXT_P5_PART2_20260614.md`

## Validation

Passed:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

Passed:

```bash
make production-p5-public-rendering-check
```

Result:

```text
Ran 6 tests — OK
P5 public rendering checks passed.
```

Passed:

```bash
make production-p4-import-check
```

Result:

```text
Ran 38 tests — OK
P4 import/export checks passed.
```

Passed:

```bash
make production-p2-tenant-hardening-check
```

Result:

```text
Ran 33 tests — OK
P2 tenant hardening checks passed.
```

Passed after a standalone rerun:

```bash
make production-p3-auth-check
```

Result:

```text
Ran 71 tests — OK
P3 authentication and RBAC checks passed.
```

The first combined P4 + P2 + P3 command chain hit the sandbox timeout at the start of P3. Running the P3 Make target alone completed cleanly.

Passed frontend type check:

```bash
cd apps/web
npm ci
npx tsc --noEmit
```

Note: `npm ci` reported 2 moderate dependency vulnerabilities from the current dependency tree. No dependency version changes were made in this bounded renderer package.

## Migration notes

No database migration is required.

## Security and tenant-safety notes

- No backend public data exposure was expanded.
- No new public API endpoint was added.
- Document buttons use only URLs already returned by the public page payload.
- Private/restricted media safety remains governed by the existing public API serializers and P2/P4 document-disclosure hardening.
- No GET/read endpoint was changed to perform seeding or writes.

## Remaining P5 gaps

The next high-value group is academic/student public page renderers, especially:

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
