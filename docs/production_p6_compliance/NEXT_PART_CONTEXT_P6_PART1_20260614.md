# Next Part Context — P6 Part 1 Completed

Date: 2026-06-14  
Project: SaaS Website Builder / HEI multi-tenant platform

## Completed part

P6 Part 1 — Compliance and Disclosure Engine Audit and Workflow Gap Map.

## Files added/updated

```text
Makefile
infra/scripts/production_p6_compliance_check.sh
apps/api/apps/disclosures/compliance_audit.py
apps/api/apps/disclosures/management/__init__.py
apps/api/apps/disclosures/management/commands/__init__.py
apps/api/apps/disclosures/management/commands/audit_compliance_engine.py
apps/api/tests/production_compliance_engine/__init__.py
apps/api/tests/production_compliance_engine/test_compliance_engine_audit.py
docs/production_p6_compliance/P6_PART1_COMPLIANCE_ENGINE_AUDIT_REPORT_20260614.md
docs/production_p6_compliance/P6_PART1_COMPLIANCE_ENGINE_AUDIT_INVENTORY_20260614.md
docs/production_p6_compliance/NEXT_PART_CONTEXT_P6_PART1_20260614.md
```

## What P6 Part 1 added

- Read-only compliance audit inventory builder.
- `audit_compliance_engine` management command.
- P6 Make target: `make production-p6-compliance-check`.
- Tests proving the audit is read-only and detects missing tenant checklist rows.
- Gap map for compliance workflow, public disclosure, evidence documents, due dates, assignment, dashboard payloads, and external compliance framework expansion.

## Current P6 findings

The existing source has a strong UGC disclosure foundation:

- Global disclosure section/item catalog.
- Tenant disclosure checklist rows.
- Draft, submit, request-changes, approve, publish workflow.
- Not Applicable workflow with required reason.
- Disclosure versions and attached evidence documents.
- Public disclosure API that exposes only published/Not Applicable content and public files.
- Compliance report/review endpoints.
- Workflow queue endpoint.
- Public P5 renderer/search/accessibility integration.

The main missing production capability is assignment/accountability:

- no assigned owner field;
- no assigned membership/role model;
- no due owner/reviewer relationship;
- no reviewer escalation policy;
- no assignment-specific audit or notification path.

## Validation status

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

Test counts observed:

```text
P6: 23 tests OK
P5: 27 tests OK
P4: 38 tests OK
P2: 33 tests OK
P3: 71 tests OK
```

## Recommended next package

P6 Part 2 — Tenant Checklist Reconciliation and Dashboard Payload Hardening.

Recommended bounded scope:

1. Add read-only reconciliation payload to compliance review:
   - missing tenant checklist codes;
   - extra tenant checklist codes;
   - catalog seeded status;
   - repair eligibility.
2. Add safe write/admin repair command:
   - `reconcile_disclosure_checklist --tenant <slug> --dry-run`;
   - default dry-run;
   - `--apply` required for writes;
   - no writes from GET endpoints.
3. Add optional admin endpoint only if current permission structure clearly supports it:
   - POST only;
   - tenant-scoped;
   - Master Admin / disclosure approver only;
   - audit logged.
4. Strengthen dashboard action summaries:
   - missing mandatory count;
   - submitted for review count;
   - approved but unpublished count;
   - overdue/due-soon count;
   - checklist repair needed flag.
5. Add tests:
   - dry-run does not write;
   - apply creates missing tenant rows;
   - cross-tenant repair is impossible;
   - GET compliance endpoints remain read-only;
   - audit event on applied repair.

## Do not do yet

Do not add owner/assignment schema in P6 Part 2 unless it becomes unavoidable. That should be P6 Part 3 after checklist reconciliation is stable.

Do not add live external crawling. Keep link checks deterministic/offline until P9 where SSRF-safe network controls can be designed.

Do not seed or repair disclosure checklist rows inside GET/read endpoints.
