# P6 Part 1 — Compliance and Disclosure Engine Audit and Workflow Gap Map

Date: 2026-06-14  
Project: SaaS Website Builder / HEI multi-tenant platform  
Scope: P6 compliance and disclosure engine audit only. No production workflow mutation or schema expansion was performed in this part.

## Objective

Start Phase P6 by auditing the existing compliance/disclosure engine from the current source tree after P5 closeout. The goal was to identify what is already implemented, what remains partial, and which next package should be implemented first.

This part is deliberately read-only. It does not seed catalog data, repair tenant checklist rows, publish disclosure content, or create workflow assignments.

## Implemented in this patch

### Backend audit inventory

Added a source-code-grounded compliance audit module:

```text
apps/api/apps/disclosures/compliance_audit.py
```

It reports:

- UGC disclosure catalog expected vs seeded state;
- disclosure model inventory;
- disclosure workflow endpoint inventory;
- frontend/public static file presence for disclosure/search pages;
- tenant checklist snapshot when `--tenant <slug>` is supplied;
- capability-by-capability P6 gap map;
- P6 acceptance-check status;
- recommended next packages.

### Management command

Added:

```text
python manage.py audit_compliance_engine --settings=config.settings.test
```

Supported options:

```text
--tenant <slug>
--format markdown|json
--output <path>
--fail-on-missing-blockers
--fail-on-missing-tenant
```

The command is safe when the selected settings database has not been migrated yet. In that case it reports database table availability instead of crashing.

### Validation script and Make target

Added:

```text
infra/scripts/production_p6_compliance_check.sh
make production-p6-compliance-check
```

The check runs:

- Django system check;
- migration dry-run check;
- compliance audit command;
- P6 audit tests;
- existing disclosure workflow tests;
- existing compliance-review tests.

### Tests

Added:

```text
apps/api/tests/production_compliance_engine/test_compliance_engine_audit.py
```

Coverage includes:

- audit inventory is read-only;
- catalog and tenant checklist counts are reported;
- missing tenant checklist rows are detected but not repaired;
- overdue and due-soon review counts are reported;
- markdown output contains the gap map and next packages;
- JSON output is machine-readable;
- command can intentionally fail on known P6 blocker gaps;
- command can intentionally fail on missing tenant slug.

### Documentation

Added:

```text
docs/production_p6_compliance/P6_PART1_COMPLIANCE_ENGINE_AUDIT_REPORT_20260614.md
docs/production_p6_compliance/P6_PART1_COMPLIANCE_ENGINE_AUDIT_INVENTORY_20260614.md
docs/production_p6_compliance/NEXT_PART_CONTEXT_P6_PART1_20260614.md
```

## Current P6 status found

Capabilities checked: 13

| Capability group | Status |
|---|---:|
| UGC catalog | Implemented |
| Tenant checklist creation | Implemented, but needs reconciliation/repair support for existing tenants |
| Draft → submit → review → approve → publish workflow | Implemented |
| Not Applicable governance | Implemented, but formal N/A approval metadata can be stronger |
| Version history | Partial |
| Evidence documents | Partial |
| Public disclosure index | Implemented |
| Compliance dashboard/readiness payload | Partial |
| Due dates and review calendar | Partial |
| Assignment and responsible roles | Missing |
| NAAC/NIRF/AISHE/IQAC formal engines | Partial/templates only |
| Public link validation | Partial/offline checks only |
| Audit events | Partial but present for core workflow actions |

Main P6 blocker: disclosure items cannot yet be assigned to a responsible sub-admin/member/role with due accountability.

## Important implementation decision

I did not add assignment fields or new workflow models in this part. P6 Part 1 is an audit/gap-map package. The next package should make a schema decision and add reconciliation/dashboard payload hardening before adding ownership and assignment fields.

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

- P6 compliance engine check: 23 tests OK
- P5 public rendering/search check: 27 tests OK
- P4 import/export check: 38 tests OK
- P2 tenant hardening check: 33 tests OK
- P3 authentication/RBAC check: 71 tests OK

Long combined Make command chains can still hit sandbox timeouts, so P4/P2/P3 checks were rerun separately and passed.

## Migration notes

No database migration is required for P6 Part 1.

## Known gaps intentionally left for next parts

- Tenant checklist reconciliation/repair command or endpoint.
- P6 dashboard payload refinements for section-level actionability.
- Responsible owner / assigned sub-admin / reviewer assignment model.
- Per-item or per-category due-date policy.
- Revision-history API with actor/document timeline.
- Formal NAAC/NIRF/AISHE/IQAC checklist framework decision.
- Live external link checks remain deferred to P9 with SSRF-safe controls.
