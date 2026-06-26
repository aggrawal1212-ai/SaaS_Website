# Next Part Context — P6 Part 7

Date: 2026-06-14  
Project: `SaaS_Website` / HEI SaaS Platform

## Current completed state

P6 Part 6 has been completed on top of the source tree that already contains P4 Parts 4–9, P5 Parts 1–12, and P6 Parts 1–5.

The system now has:

- UGC checklist foundation.
- Explicit tenant checklist reconciliation.
- Compliance dashboard payload and frontend screen.
- Owner/reviewer assignment fields and endpoints.
- Global compliance framework registry.
- Public disclosure index with freshness labels.
- Public disclosure item permalinks:
  - API: `/api/v1/public/<tenant_slug>/disclosures/<item_code>/`
  - Frontend: `/<tenantSlug>/disclosures/<code>`

## Important invariants to preserve

- Do not seed or repair checklist/catalog rows from GET/read endpoints.
- Public disclosure APIs must expose only published versions and Not Applicable items.
- Public disclosure APIs must never expose private/restricted file assets.
- Tenant scoping must reject direct UUID/code references from another institution.
- Non-UGC frameworks remain catalog-only until formal item catalogs are reviewed and implemented.

## Validation status from P6 Part 6

Passed:

- `python manage.py check --settings=config.settings.test`
- `python manage.py makemigrations --check --dry-run --settings=config.settings.test`
- `make production-p6-compliance-check` — 50 tests OK
- `make production-p5-public-rendering-check` — 27 tests OK
- `make production-p4-import-check` — 38 tests OK
- `make production-p2-tenant-hardening-check` — 33 tests OK
- `make production-p3-auth-check` — 71 tests OK
- `cd apps/web && npm ci && npx tsc --noEmit`

Known frontend dependency note: `npm ci` reports 2 moderate vulnerabilities in the existing dependency tree. Do not run `npm audit fix` unless the next package is explicitly dependency remediation.

## Recommended next package

### P6 Part 7 — Compliance Assignment Reminders and Escalation Policy

Recommended bounded backend-first scope:

1. Inspect the existing notifications/reminder code before modifying anything.
2. Add a read-only reminder candidate service for disclosure assignment and review deadlines.
3. Add a management command with dry-run default, for example:
   - `generate_disclosure_reminders --tenant <slug> --dry-run`
   - require explicit `--send` or `--apply` for writes/notifications.
4. Candidate categories should likely include:
   - owner due date overdue;
   - owner due date due soon;
   - reviewer due date overdue;
   - reviewer due date due soon;
   - next public review overdue;
   - next public review due soon.
5. Add audit events only when reminders are actually generated/sent, not during dry-run.
6. Add tests for tenant scoping, dry-run safety, duplicate suppression if supported, and permission boundaries.

Do not add external email sending unless the existing codebase already has a safe local scaffold. Prefer an internal notification/reminder record or dry-run payload first.

## Later P6 packages

- Disclosure revision history and evidence timeline.
- Public disclosure freshness filtering.
- Sitemap inclusion for individual disclosure item permalinks.
- Formal NAAC/NIRF/AISHE/IQAC item catalogs after domain review.
- Evidence-document review/expiry lifecycle in coordination with P7.
