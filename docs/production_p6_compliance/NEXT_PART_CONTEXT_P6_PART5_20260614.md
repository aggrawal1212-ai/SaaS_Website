# Next Part Context — P6 Part 6

Date: 2026-06-14  
Project: `SaaS_Website` / HEI SaaS Platform

## Current Completed State

P6 Part 5 implemented the compliance dashboard frontend and framework registry UI.

Completed in this part:

- typed frontend client support for:
  - `GET /api/v1/disclosures/frameworks/`;
  - `GET /api/v1/disclosures/dashboard/`;
  - `GET /api/v1/disclosures/assigned-to-me/`.
- rich `/dashboard/compliance` UI with:
  - readiness cards;
  - framework registry cards;
  - “Checklist active” UGC state;
  - “Framework registered; checklist not yet enabled” NAAC/NIRF/AISHE/IQAC state;
  - assigned-to-me owner queue;
  - assigned-to-me reviewer queue;
  - unassigned mandatory items;
  - overdue review items;
  - approved-but-not-public items;
  - workflow queue totals;
  - checklist reconciliation status.
- backend read-only payload improvement:
  - `attention.unassigned_mandatory` in `services.compliance_dashboard()`.
- test coverage for the unassigned mandatory frontend queue payload.

Validation passed:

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

`npm run build` compiled successfully and reached TypeScript, but timed out before clean exit in the sandbox. Do not mark it as a full build pass.

## Important Guardrails

- Do not seed or repair checklist rows inside GET/read endpoints.
- Do not create checklist rows for catalog-only frameworks.
- Do not say NAAC/NIRF/AISHE/IQAC are complete compliance engines yet.
- Keep UGC Public Self-Disclosure as the only checklist-enabled framework until later domain-reviewed catalogs are implemented.
- Continue to preserve tenant scoping on all disclosure/framework/assignment payloads.

## Recommended Next Package

### P6 Part 6 — Public Disclosure Freshness Labels and Item Permalinks

Bounded scope:

1. Add public-facing item permalink support for each disclosure item, for example:

```text
/<tenantSlug>/disclosures#<itemCode>
```

or a dedicated route if the current frontend architecture supports it safely.

2. Add freshness/status labels on the public disclosure page:

- Last updated date.
- Next review due date where applicable.
- Review overdue label where applicable.
- Not Applicable with reason label.

3. Add backend public disclosure payload fields if missing:

- item code/anchor slug;
- published date;
- last reviewed date;
- next review due date;
- freshness status.

4. Add tests for:

- published item exposes safe freshness metadata;
- draft/submitted/approved private content remains hidden;
- overdue public item is labelled but still visible;
- Not Applicable item shows reason safely;
- tenant isolation for public disclosure permalinks.

5. Update docs and P6 audit inventory.

## Later P6 Packages

- P6 Part 7 — Compliance Assignment Form UI for Owner/Reviewer/Due Dates.
- P6 Part 8 — Compliance Assignment Reminders and Escalation Policy.
- P6 Part 9 — Framework-specific checklist expansion after domain review.
