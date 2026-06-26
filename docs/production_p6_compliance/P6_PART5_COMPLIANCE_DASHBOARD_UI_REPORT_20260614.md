# P6 Part 5 — Compliance Dashboard UI and Framework Registry Frontend Report

Date: 2026-06-14  
Project: `SaaS_Website` / HEI SaaS Platform

## Scope

This part implements the bounded frontend/admin-dashboard slice recommended after P6 Part 4:

- consume the framework registry endpoint;
- consume the frontend-friendly compliance dashboard endpoint;
- consume the assigned-to-me disclosure queue endpoint;
- expose framework status without overstating catalog-only frameworks;
- show owner/reviewer accountability queues and review-risk areas.

No new database model was added. The only backend change is a read-only dashboard payload improvement so the frontend can render unassigned mandatory items explicitly.

## Implemented

### Frontend API client

Extended `apps/web/src/lib/compliance-review.ts` with typed clients for:

- `GET /api/v1/disclosures/frameworks/`
- `GET /api/v1/disclosures/dashboard/`
- `GET /api/v1/disclosures/assigned-to-me/`

Added TypeScript interfaces for:

- compliance framework registry rows;
- compliance dashboard cards;
- reconciliation summary;
- assigned-owner/reviewer queues;
- assignment metadata on disclosure rows.

### Dashboard UI

Reworked `apps/web/src/app/dashboard/compliance/compliance-review-client.tsx` into a richer compliance command screen.

The dashboard now shows:

- compliance readiness cards;
- owner/reviewer assignment counters;
- mandatory items without owner;
- framework registry cards;
- assigned-to-me owner queue;
- assigned-to-me reviewer queue;
- unassigned mandatory item list;
- overdue review item list;
- approved-but-not-public list;
- weakest UGC sections;
- workflow queue totals;
- checklist reconciliation status.

### Framework registry copy

The UI now uses explicit safe language:

- UGC Public Self-Disclosure: “Checklist active”.
- NAAC/NIRF/AISHE/IQAC: “Framework registered; checklist not yet enabled”.

This prevents the product from implying that catalog-only frameworks are complete compliance engines.

### Backend payload improvement

`services.compliance_dashboard()` now includes:

```text
attention.unassigned_mandatory
```

This is a read-only derived list. It does not seed, repair, or mutate checklist rows.

### Tests

Added coverage proving the dashboard payload exposes a frontend-friendly unassigned mandatory queue and does not include items that already have an owner.

## Files Changed

```text
apps/api/apps/disclosures/services.py
apps/api/tests/production_compliance_engine/test_disclosure_assignment_accountability.py
apps/web/src/lib/compliance-review.ts
apps/web/src/app/dashboard/compliance/compliance-review-client.tsx
docs/production_p6_compliance/P6_PART5_COMPLIANCE_DASHBOARD_UI_REPORT_20260614.md
docs/production_p6_compliance/P6_PART5_COMPLIANCE_DASHBOARD_UI_INVENTORY_20260614.md
docs/production_p6_compliance/NEXT_PART_CONTEXT_P6_PART5_20260614.md
```

## Validation

Passed:

```text
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
make production-p6-compliance-check        # 45 tests OK
make production-p5-public-rendering-check  # 27 tests OK
make production-p4-import-check            # 38 tests OK
make production-p2-tenant-hardening-check  # 33 tests OK
make production-p3-auth-check              # 71 tests OK
cd apps/web && npm ci
cd apps/web && npx tsc --noEmit
```

Build note:

```text
npm run build
```

compiled successfully and reached the TypeScript phase, but the sandbox timed out before clean exit. Since `npx tsc --noEmit` passed independently, TypeScript validation is covered, but the build is not marked as a clean full pass.

## Dependency Note

`npm ci` still reports 2 moderate frontend dependency vulnerabilities in the existing dependency tree. No dependency remediation was performed in this bounded part.

## Migration Notes

No migration is required for this part.

P6 Part 4 still requires the already documented local setup after applying the P6 Part 4 migration:

```bash
cd apps/api
python manage.py migrate --settings=config.settings.local_sqlite
python manage.py seed_platform --settings=config.settings.local_sqlite
```

## Production Notes

This dashboard is still an administrative readiness UI, not a legal compliance guarantee. NAAC/NIRF/AISHE/IQAC remain catalog-only until their item catalogs and workflows are formally designed and tested.
