# P6 Part 5 — Compliance Dashboard UI Inventory

Date: 2026-06-14

## Frontend Routes

| Route | Status | Notes |
|---|---|---|
| `/dashboard/compliance` | Updated | Rich compliance dashboard UI using P6 dashboard/framework/assigned APIs. |
| `/dashboard/disclosures` | Existing | Checklist workflow remains the item-management screen. |
| `/dashboard/disclosures/[itemId]` | Existing | Item editor/review/publish screen remains unchanged in this part. |

## Frontend API Coverage

| Endpoint | Frontend function | Status |
|---|---|---|
| `GET /api/v1/disclosures/frameworks/` | `fetchComplianceFrameworks()` | Added |
| `GET /api/v1/disclosures/dashboard/` | `fetchComplianceDashboard()` | Added |
| `GET /api/v1/disclosures/assigned-to-me/` | `fetchAssignedDisclosures()` | Added |
| `GET /api/v1/disclosures/compliance-review/` | `fetchComplianceReview()` | Preserved for compatibility |

## Dashboard Sections

| Section | Source | Status |
|---|---|---|
| Readiness metric cards | `/disclosures/dashboard/` | Added |
| Owner/reviewer assignment counters | `/disclosures/dashboard/` | Added |
| Framework registry cards | `/disclosures/frameworks/` | Added |
| My owned items | `/disclosures/assigned-to-me/` | Added |
| My review items | `/disclosures/assigned-to-me/` | Added |
| Unassigned mandatory items | `/disclosures/dashboard/` | Added |
| Overdue review items | `/disclosures/dashboard/` | Added |
| Approved but not public | `/disclosures/dashboard/` | Added |
| Weakest UGC sections | `/disclosures/dashboard/` | Added |
| Workflow totals | `/disclosures/dashboard/` | Added |
| Checklist reconciliation | `/disclosures/dashboard/` | Added |

## Framework UI State

| Framework | UI State | Readiness Meaning |
|---|---|---|
| UGC Public Self-Disclosure | Checklist active | Counted in active checklist/readiness. |
| NAAC | Framework registered; checklist not yet enabled | Planning visibility only. |
| NIRF | Framework registered; checklist not yet enabled | Planning visibility only. |
| AISHE | Framework registered; checklist not yet enabled | Planning visibility only. |
| IQAC | Framework registered; checklist not yet enabled | Planning visibility only. |

## Backend Payload Addition

`services.compliance_dashboard()` now returns:

```text
attention.unassigned_mandatory
```

This is a derived read-only list from existing compliance review data. It does not call checklist repair or seeding logic.

## Guardrails Verified

- No catalog-only framework generates tenant checklist rows from frontend reads.
- No GET/read endpoint seeds or repairs checklist rows.
- Assigned queues are tenant-scoped by backend membership resolution.
- Catalog-only frameworks are not described as compliance-complete.
- No migration was added in this part.

## Remaining UI Gaps

- No assignment editor UI yet. P6 Part 3 added backend assignment endpoints, but the frontend still lacks an owner/reviewer assignment form.
- No reminder/escalation UI yet.
- No framework-specific checklist UI for NAAC/NIRF/AISHE/IQAC yet because those catalogs are intentionally not designed.
