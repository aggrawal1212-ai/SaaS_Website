# P6 Part 7 — Compliance Assignment Reminders and Escalation Policy

Date: 2026-06-14  
Project: SaaS Website Builder / HEI compliance engine

## Scope

This bounded package adds a local-first reminder and escalation policy for assigned UGC disclosure work. It does not introduce email delivery, background scheduling, or a notification transport. The goal is to make reminder evaluation deterministic, tenant-scoped, testable, visible in the dashboard, and auditable before a later notifications/operations phase sends real messages.

## Implemented

### Backend reminder policy

Added fixed reminder-policy constants and service logic in `apps/api/apps/disclosures/services.py`:

- Owner due-soon window: 7 days.
- Reviewer due-soon window: 7 days.
- Public review-cycle due-soon window: 30 days.
- Escalation threshold: overdue by 3 days, or high/critical priority.
- Transport mode: `audit_only`.
- Email delivery: disabled.

The new reminder report classifies tenant disclosure items into these buckets:

- `owner_overdue`
- `owner_due_soon`
- `reviewer_overdue`
- `reviewer_due_soon`
- `public_review_overdue`
- `public_review_due_soon`
- `unassigned_mandatory`
- `missing_reviewer`

It also returns escalation candidates with severity and suggested action.

### Backend API

Added tenant-scoped endpoint:

```text
GET  /api/v1/disclosures/reminders/
POST /api/v1/disclosures/reminders/
```

`GET` is read-only and requires `disclosures.view`.

`POST` requires `disclosures.assign`. It is dry-run by default. Sending `{ "dry_run": false }` records one audit event, `disclosure.reminder_report_emitted`, but does not send email.

### Management command

Added dry-run-first command:

```bash
python manage.py evaluate_disclosure_reminders --tenant <slug>
python manage.py evaluate_disclosure_reminders --tenant <slug> --format json
python manage.py evaluate_disclosure_reminders --tenant <slug> --emit
python manage.py evaluate_disclosure_reminders --tenant <slug> --fail-on-critical
```

`--emit` records the audit event only. It does not send email.

### Dashboard payload and frontend

`GET /api/v1/disclosures/dashboard/` now includes a `reminders` section with:

- summary counts;
- policy thresholds;
- reminder buckets;
- escalation candidates;
- admin escalation recipients;
- transport/email flags.

The compliance dashboard UI now displays:

- owner overdue count;
- reviewer overdue count;
- due-soon reminder count;
- escalation count;
- policy thresholds;
- audit-only transport status;
- first escalation candidates and suggested actions.

### Audit inventory

Updated the P6 audit inventory to reflect that reminder/escalation evaluation exists, while actual notification delivery remains intentionally deferred.

## Security and tenant-isolation behavior

- All reminder queries use `TenantDisclosureItem.objects.for_tenant(tenant)`.
- Cross-tenant assignments and rows are not returned.
- GET/dashboard endpoints are read-only and do not seed, repair, or emit reminders.
- POST emit is permission-gated with `disclosures.assign`.
- No email addresses from another tenant are included.
- No public/draft disclosure content is exposed through reminder reports beyond admin-authenticated workflow metadata.

## Validation

Passed:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

Passed targeted suites:

```bash
make production-p6-compliance-check     # 58 tests OK
make production-p5-public-rendering-check # 27 tests OK
make production-p4-import-check          # 38 tests OK
make production-p2-tenant-hardening-check # 33 tests OK
make production-p3-auth-check            # 71 tests OK
```

Passed frontend validation:

```bash
cd apps/web
npm ci
npx tsc --noEmit
```

`npm ci` still reports 2 moderate dependency vulnerabilities already present in the existing frontend dependency tree. No dependency remediation was attempted in this package.

## Migration notes

No database migration is required.

## Limitations intentionally left for later

- No actual email/SMS/in-app notification delivery.
- No persisted per-tenant reminder preferences.
- No reminder schedule table or delivery log table.
- No background task scheduling for reminders.
- No per-item assignment editing UI beyond dashboard visibility and the existing API.

These should be handled after notification transport and operations design are finalized.

## Next safe package

P6 Part 8 — Disclosure Revision History and Evidence Timeline.
