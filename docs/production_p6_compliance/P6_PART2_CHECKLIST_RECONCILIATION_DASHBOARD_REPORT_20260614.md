# P6 Part 2 — Tenant Checklist Reconciliation and Dashboard Payload Hardening

Date: 2026-06-14  
Project: SaaS Website Builder / HEI multi-tenant platform  
Scope: P6 compliance/disclosure engine backend hardening only.

## Objective

Implement the next safe P6 package after the compliance audit: tenant checklist reconciliation and frontend-ready dashboard payloads. This package preserves the rule that GET/read endpoints must not seed or repair data.

## Implemented

### Read-only reconciliation plan

Added a pure read helper:

```text
apps.disclosures.services.checklist_reconciliation_plan(tenant)
```

It reports:

- expected checklist item count;
- current tenant checklist item count;
- missing tenant checklist rows;
- extra tenant checklist rows;
- row-level metadata for each missing disclosure definition;
- whether repair is available.

This helper performs no writes.

### Explicit tenant checklist repair service

Added:

```text
apps.disclosures.services.reconcile_tenant_checklist(...)
```

It creates only missing `TenantDisclosureItem` rows for the current tenant and returns a before/after reconciliation report. It is idempotent and records an audit event only when rows are actually created.

The existing `ensure_checklist()` now delegates to this explicit reconciliation service, but it remains for create/seed flows only. GET/read endpoints do not call it.

### Dashboard payload

Added:

```text
apps.disclosures.services.compliance_dashboard(tenant)
```

This returns frontend-friendly data for a future compliance dashboard:

- summary cards;
- status counts;
- section compliance rows;
- workflow queues;
- reconciliation status;
- critical missing items;
- overdue/due-soon review calendar;
- recommended actions.

The dashboard service is read-only and does not repair missing rows.

### API endpoints

Added:

```text
GET  /api/v1/disclosures/dashboard/
GET  /api/v1/disclosures/checklist/reconcile/
POST /api/v1/disclosures/checklist/reconcile/
```

Endpoint behavior:

- `GET /dashboard/` returns dashboard payload only.
- `GET /checklist/reconcile/` previews missing checklist rows only.
- `POST /checklist/reconcile/` repairs the current tenant checklist only.
- `POST` supports `{"dry_run": true}`.
- `POST` requires `disclosures.edit`.
- tenant resolution remains membership/host scoped through the existing middleware and permission stack.

### Management command

Added:

```text
python manage.py reconcile_disclosure_checklist --tenant <slug>
```

The command is dry-run by default. Writes require:

```text
--apply
```

Supported options:

```text
--tenant <slug>
--apply
--format markdown|json
--output <path>
--fail-on-missing
```

### Audit inventory update

Updated the P6 compliance audit inventory to include:

- compliance dashboard endpoint;
- reconciliation preview endpoint;
- reconciliation repair endpoint;
- updated P6 acceptance check for tenant checklist reconciliation.

## Files changed or added

```text
apps/api/apps/disclosures/services.py
apps/api/apps/disclosures/views.py
apps/api/apps/disclosures/urls.py
apps/api/apps/disclosures/compliance_audit.py
apps/api/apps/disclosures/management/commands/reconcile_disclosure_checklist.py
apps/api/tests/production_compliance_engine/test_checklist_reconciliation_dashboard.py
apps/api/tests/production_compliance_engine/test_compliance_engine_audit.py
docs/production_p6_compliance/P6_PART2_COMPLIANCE_ENGINE_AUDIT_INVENTORY_20260614.md
docs/production_p6_compliance/P6_PART2_CHECKLIST_RECONCILIATION_DASHBOARD_REPORT_20260614.md
docs/production_p6_compliance/NEXT_PART_CONTEXT_P6_PART2_20260614.md
```

## Validation summary

Passed:

```bash
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
make production-p6-compliance-check
make production-p5-public-rendering-check
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
```

Observed test counts:

```text
P6: 33 tests OK
P5: 27 tests OK
P4: 38 tests OK
P2: 33 tests OK
P3: 71 tests OK
```

A long combined Make command timed out while entering later targets. The affected targets were rerun separately and passed.

## Migration notes

No database migration is required.

## Important safety notes

- No GET/read endpoint performs checklist repair or seeding.
- Checklist repair is explicit through POST or the management command with `--apply`.
- The repair action is tenant-scoped.
- Cross-tenant rows are not repaired or exposed.
- Missing global catalog definitions are not created by this package; global catalog seeding remains in the existing seed/platform flow.

## Remaining P6 gaps

- Disclosure items still cannot be assigned to a responsible sub-admin/member/role.
- No reviewer/escalation assignment workflow exists.
- Review cadence is still global and not per disclosure category/item.
- NAAC/NIRF/AISHE/IQAC remain public page/template support, not formal checklist engines.
- Dedicated frontend compliance dashboard UI remains pending.
