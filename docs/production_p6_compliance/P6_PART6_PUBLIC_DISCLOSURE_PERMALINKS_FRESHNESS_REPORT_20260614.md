# P6 Part 6 — Public Disclosure Freshness Labels and Item Permalinks

Date: 2026-06-14  
Project: `SaaS_Website` / HEI SaaS Platform  
Scope: Compliance and disclosure engine, public disclosure presentation

## Objective

Add a stable public item-level disclosure URL contract and public freshness labels without exposing draft, submitted, approved-but-unpublished, private document, or cross-tenant disclosure data.

This package keeps the implementation bounded to P6 public disclosure behavior. It does not add reminder scheduling, document lifecycle metadata, or non-UGC framework checklist engines.

## Implemented

### Backend

- Added public disclosure freshness metadata for every public disclosure row.
- Added freshness states:
  - `fresh`
  - `due_soon`
  - `overdue`
  - `not_applicable`
  - `unknown`
- Added freshness severity values:
  - `ok`
  - `warning`
  - `critical`
  - `neutral`
- Added disclosure public permalink fields:
  - `public_code`
  - `anchor_id`
  - `public_url`
  - `section_url`
- Added summary counters:
  - `review_due_soon_items`
  - `review_overdue_items`
- Added stable anonymous item-detail endpoint:
  - `GET /api/v1/public/<tenant_slug>/disclosures/<item_code>/`
- Kept item-code lookup case-insensitive so existing printed UGC codes such as `UGC-A-01` still work.
- Preserved public safety:
  - unpublished drafts return 404;
  - approved-but-unpublished content remains private;
  - cross-tenant item lookup returns 404;
  - only public file assets are serialized;
  - public endpoints still use public-site launch/maintenance guards.

### Frontend

- Added reusable `PublicDisclosureItemCard` component.
- Reworked the public disclosure index to show:
  - item permalink;
  - status pill;
  - freshness pill;
  - last public update;
  - last reviewed date;
  - next review due date.
- Added public item-detail route:
  - `/<tenantSlug>/disclosures/<code>`
- Added metadata for item detail pages.
- Updated homepage disclosure links to prefer `public_url` when present.

### Audit and tests

- Updated P6 compliance audit inventory to recognize public permalink/freshness support.
- Added endpoint inventory entry for the public item-detail endpoint.
- Added static file inventory entries for the item-detail route and reusable disclosure card.
- Added tests for:
  - list freshness metadata and summary counters;
  - item permalink detail payload;
  - case-insensitive public code lookup;
  - unpublished disclosure 404;
  - cross-tenant public item rejection;
  - overdue and Not Applicable freshness labels.

## Validation

Passed:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

Passed:

```bash
cd ../../
make production-p6-compliance-check
```

Result: 50 tests OK.

Passed:

```bash
make production-p5-public-rendering-check
```

Result: 27 tests OK.

Passed:

```bash
make production-p4-import-check
```

Result: 38 tests OK.

Passed:

```bash
make production-p2-tenant-hardening-check
```

Result: 33 tests OK.

Passed:

```bash
make production-p3-auth-check
```

Result: 71 tests OK.

Passed:

```bash
cd apps/web
npm ci
npx tsc --noEmit
```

`npm ci` still reports 2 moderate vulnerabilities in the existing frontend dependency tree. No dependency remediation was performed in this package.

## Migration notes

No database migration is required for P6 Part 6.

## Known limitations intentionally left for later

- Freshness is currently derived from existing `last_reviewed_at` and `next_review_due_at` fields. There is no separate evidence-document freshness lifecycle yet.
- No public filtering by freshness status was added.
- No reminder or escalation scheduling was added.
- No sitemap inclusion of individual disclosure item permalinks was added in this part; that can be done as a small later SEO enhancement.
- Non-UGC frameworks remain catalog-only.

## Next safe package

P6 Part 7 — Compliance Assignment Reminders and Escalation Policy.
