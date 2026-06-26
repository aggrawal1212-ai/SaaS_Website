# P6 Compliance and Disclosure Engine Audit

Generated at: `2026-06-14 19:00:45.055444+00:00`

## Summary

- Capabilities checked: 13
- Implemented: 5
- Partially implemented: 7
- Missing: 1
- Blocking gaps: 1
- Catalog sections expected: 10
- Catalog items expected: 61
- Catalog seeded complete: False

## Capability Gap Map

| Capability | Status | Evidence | Gap | Next action |
|---|---|---|---|---|
| `ugc_catalog` | implemented | DisclosureSection, DisclosureItemDefinition, disclosure catalog seed data | Needs periodic legal/domain review against the latest UGC disclosure matrix. | Add owner-reviewed catalog versioning in a later P6 package. |
| `tenant_checklist` | implemented | TenantDisclosureItem plus tenant-create signal and explicit checklist reconciliation endpoint | Existing tenants can be repaired through a tenant-scoped POST endpoint; catalog legal/domain review still remains. | Keep reconciliation as an explicit write action; do not call it from GET/read dashboard endpoints. |
| `draft_submit_approve_publish_workflow` | implemented | Draft, submit, request changes, approve and publish services and endpoints | Workflow exists, but no assignment/owner handoff model is present. | Add responsible owner/sub-admin assignment in P6 workflow hardening. |
| `not_applicable_governance` | implemented | allow_not_applicable, applicability_status, reason-required service action | No separate approval trail specifically for Not Applicable beyond audit event and item fields. | Add stronger Not Applicable review metadata if institutions need formal approval records. |
| `version_history` | implemented_partial | TenantDisclosureVersion with archived published versions retained | API surfaces version counts/basic fields but not a complete revision-history timeline with documents and actor labels. | Add admin revision-history endpoint and UI in a later P6 package. |
| `evidence_documents` | implemented_partial | TenantDisclosureDocument maps FileAsset to disclosure versions | No document review-date, expiry-date, ownership, or replacement lifecycle is tied to disclosure evidence. | Coordinate with P7 document lifecycle for evidence freshness and version replacement. |
| `public_disclosure_index` | implemented | PublicDisclosureListView exposes only published/Not Applicable items and public FileAsset URLs | Public page can show disclosures, but no formal item-level public permalink contract exists yet. | Add stable item anchors/permalinks and public freshness labels if required. |
| `readiness_dashboard` | implemented_partial | compliance_report, compliance_review, workflow_queue, and compliance dashboard payload endpoints | Backend dashboard payload is hardened; dedicated P6 dashboard UI closeout still remains. | Add dashboard workflow polish in a later P6 frontend package. |
| `due_dates_and_review_calendar` | implemented_partial | last_reviewed_at, next_review_due_at and expiry task scaffold | Review cycle is global; there is no per-category/item due-date policy, owner reminder preference, or escalation rule. | Add per-item review policy and reminder scheduling in P6/P9. |
| `assignment_and_responsible_roles` | missing | No owner, assigned_membership, due_owner_role, or reviewer assignment field on disclosure models | Compliance items cannot yet be assigned to a named sub-admin/role with due accountability. | Add assignment model/fields and object-permission integration. |
| `naac_nirf_aishe_iqac_modules` | implemented_partial | Public renderers and page types exist for IQAC, NAAC, NIRF, AISHE | They are template/page renderers, not formal checklist engines like UGC disclosure items. | Decide whether to extend DisclosureItemDefinition into multiple compliance frameworks. |
| `public_link_validation` | implemented_partial | P5 broken-link readiness validates public route/document references offline | No scheduled crawler or live external URL checking is implemented. | Move live link checks to P9 operations with safe timeout and SSRF controls. |
| `audit_events` | implemented_partial | Disclosure workflow calls audit.record for core actions | Audit coverage should be reviewed for every future assignment/review reminder action. | Maintain action-to-audit mapping as P6 expands. |

## P6 Acceptance Checks

| Check | Status | Note |
|---|---|---|
| `master_admin_status_at_glance` | implemented_partial | compliance dashboard payload provides status cards; dedicated dashboard UX remains. |
| `tenant_checklist_reconciliation` | implemented | Tenant-scoped reconciliation plan and explicit POST repair endpoint are present. |
| `ugc_disclosure_page_generated` | implemented | Public disclosure API and public renderer are present. |
| `items_assignable_to_subadmins` | missing | No assignment field/model exists for disclosure items. |
| `public_disclosures_searchable_accessible` | implemented_partial | Published disclosures are indexed/searchable; accessibility was hardened in P5. |
| `missing_pending_expired_indicators` | implemented_partial | Compliance review reports missing/pending/expired states; UI/workflow polish remains. |

## Endpoint Inventory

- `GET /api/v1/disclosures/sections/` — Disclosure catalog sections (implemented)
- `GET /api/v1/disclosures/items/` — Tenant disclosure checklist (implemented)
- `GET /api/v1/disclosures/items/<id>/` — Tenant disclosure item detail (implemented)
- `PATCH/PUT /api/v1/disclosures/items/<id>/draft/` — Create/update draft evidence content (implemented)
- `POST /api/v1/disclosures/items/<id>/draft/documents/` — Attach tenant-owned document to draft (implemented)
- `POST /api/v1/disclosures/items/<id>/submit/` — Submit draft for review (implemented)
- `POST /api/v1/disclosures/items/<id>/request-changes/` — Reviewer requests changes (implemented)
- `POST /api/v1/disclosures/items/<id>/approve/` — Reviewer approves submitted version (implemented)
- `POST /api/v1/disclosures/items/<id>/publish/` — Publish approved version (implemented)
- `POST /api/v1/disclosures/items/<id>/mark-not-applicable/` — Mark allowed item Not Applicable with reason (implemented)
- `POST /api/v1/disclosures/items/<id>/reopen-applicable/` — Reopen a Not Applicable item (implemented)
- `GET /api/v1/disclosures/workflow-queue/` — Dashboard workflow buckets (implemented)
- `GET /api/v1/disclosures/compliance-report/` — Basic compliance percentage (implemented)
- `GET /api/v1/disclosures/compliance-review/` — Detailed readiness-style compliance review (implemented)
- `GET /api/v1/disclosures/dashboard/` — Frontend-friendly compliance dashboard cards, queues, and reconciliation summary (implemented)
- `GET /api/v1/disclosures/checklist/reconcile/` — Preview missing tenant checklist rows without mutating data (implemented)
- `POST /api/v1/disclosures/checklist/reconcile/` — Explicit tenant-scoped checklist repair action (implemented)
- `GET /api/v1/public/<tenant>/disclosures/` — Anonymous public disclosure index (implemented)

## Model Inventory

- `DisclosureSection`: tenant-owned=False; important fields=code, name, sequence, is_mandatory
- `DisclosureItemDefinition`: tenant-owned=False; important fields=section, code, title, is_mandatory, allow_not_applicable, expected_content_type
- `TenantDisclosureItem`: tenant-owned=True; important fields=tenant, definition, status, applicability_status, current_version, last_reviewed_at, next_review_due_at
- `TenantDisclosureVersion`: tenant-owned=True; important fields=item, tenant, version_number, content_body, structured_data, external_links, status, submitted_by, approved_by, published_by, published_at
- `TenantDisclosureDocument`: tenant-owned=True; important fields=tenant, version, file_asset, document_label, is_primary

## Recommended Next Packages

- P6 Part 3 - Disclosure Ownership, Assignment, Due Dates, and Reviewer Accountability
- P6 Part 4 - Compliance Framework Expansion Decision: UGC-only vs NAAC/NIRF/AISHE/IQAC checklists
- P6 Part 5 - Compliance Dashboard UI and Public Disclosure Freshness Labels
