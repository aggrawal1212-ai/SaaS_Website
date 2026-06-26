# P6 Compliance and Disclosure Engine Audit

Generated at: `2026-06-14 22:06:55.163620+00:00`

## Summary

- Part: P6 Part 9 - Evidence Document Freshness and Replacement Policy
- Capabilities checked: 14
- Implemented: 9
- Partially implemented: 5
- Missing: 0
- Blocking gaps: 0
- Catalog sections expected: 10
- Catalog items expected: 61
- Frameworks expected: 5
- Frameworks seeded: 0
- Framework registry seeded complete: False
- Catalog seeded complete: False

## Capability Gap Map

| Capability | Status | Evidence | Gap | Next action |
|---|---|---|---|---|
| `ugc_catalog` | implemented | DisclosureSection, DisclosureItemDefinition, disclosure catalog seed data | Needs periodic legal/domain review against the latest UGC disclosure matrix. | Add owner-reviewed catalog versioning in a later P6 package. |
| `tenant_checklist` | implemented | TenantDisclosureItem plus tenant-create signal and explicit checklist reconciliation endpoint | Existing tenants can be repaired through a tenant-scoped POST endpoint; catalog legal/domain review still remains. | Keep reconciliation as an explicit write action; do not call it from GET/read dashboard endpoints. |
| `draft_submit_approve_publish_workflow` | implemented | Draft, submit, request changes, approve and publish services and endpoints | Workflow now has owner/reviewer assignment fields, tenant-scoped assignment endpoints, and audit-only reminder/escalation evaluation. | Connect actual notification delivery after the notifications/operations transport is productionized. |
| `not_applicable_governance` | implemented | allow_not_applicable, applicability_status, reason-required service action | No separate approval trail specifically for Not Applicable beyond audit event and item fields. | Add stronger Not Applicable review metadata if institutions need formal approval records. |
| `version_history` | implemented | TenantDisclosureVersion rows are retained, archived published versions are preserved, and the authenticated item timeline endpoint exposes actor labels plus evidence summaries | Timeline is backend/API-ready; dedicated admin UI polish can be added later if needed. | Keep revision-history reads tenant-scoped and continue coordinating evidence replacement lifecycle with P7. |
| `evidence_documents` | implemented | TenantDisclosureDocument maps FileAsset to disclosure versions and now stores evidence review due date, expiry date, replacement status, replacement target and lifecycle audit metadata | Evidence lifecycle is scoped to compliance evidence mappings; broader FileAsset versioning/storage governance remains P7 work. | Use P7 to harden global document versioning, storage lifecycle, virus scanning and signed/private delivery. |
| `public_disclosure_index` | implemented | PublicDisclosureListView and PublicDisclosureDetailView expose only published/Not Applicable items, public FileAsset URLs, stable item permalinks, and freshness labels | Public disclosure index is now permalink/freshness aware; richer public sorting/filtering can still be added later if needed. | Keep public disclosure item URLs stable and include them in future sitemap/search refinements. |
| `readiness_dashboard` | implemented_partial | compliance_report, compliance_review, workflow_queue, and compliance dashboard payload endpoints | Backend dashboard payload is hardened; dedicated P6 dashboard UI closeout still remains. | Add dashboard workflow polish in a later P6 frontend package. |
| `due_dates_and_review_calendar` | implemented_partial | last_reviewed_at, next_review_due_at and expiry task scaffold | Per-item owner/reviewer due dates are evaluated by a dry-run-first reminder policy with due-soon, overdue and escalation buckets. | Add persisted reminder preferences and email/notification delivery in P9 operations. |
| `assignment_and_responsible_roles` | implemented | TenantDisclosureItem has assigned_owner_membership, assigned_reviewer_membership, due dates, priority, assignment endpoint, and assigned-to-me queue | Assignment queues now feed dashboard and reminder/escalation policy payloads; dedicated per-item assignment editing UI remains. | Add per-item assignment editing UI and notification transport in later packages. |
| `multi_framework_registry` | implemented | ComplianceFramework registry defines UGC as checklist-enabled and NAAC/NIRF/AISHE/IQAC as catalog-only framework rows | Non-UGC frameworks intentionally do not create tenant checklist rows until their formal item catalogs are added. | Use the framework registry as the foundation for later NAAC/NIRF/AISHE/IQAC checklist packages. |
| `naac_nirf_aishe_iqac_modules` | implemented_partial | Public renderers, page types, and catalog-only ComplianceFramework rows exist for IQAC, NAAC, NIRF, AISHE | They are registered frameworks, not formal checklist engines like UGC disclosure items. | Add dedicated framework item definitions after domain/compliance review for each framework. |
| `public_link_validation` | implemented_partial | P5 broken-link readiness validates public route/document references offline | No scheduled crawler or live external URL checking is implemented. | Move live link checks to P9 operations with safe timeout and SSRF controls. |
| `audit_events` | implemented_partial | Disclosure workflow calls audit.record for core actions | Audit coverage should be reviewed for every future assignment/review reminder action. | Maintain action-to-audit mapping as P6 expands. |

## P6 Acceptance Checks

| Check | Status | Note |
|---|---|---|
| `master_admin_status_at_glance` | implemented_partial | compliance dashboard payload provides status cards; dedicated dashboard UX remains. |
| `tenant_checklist_reconciliation` | implemented | Tenant-scoped reconciliation plan and explicit POST repair endpoint are present. |
| `ugc_disclosure_page_generated` | implemented | Public disclosure API and public renderer are present. |
| `items_assignable_to_subadmins` | implemented | Tenant-scoped owner/reviewer assignment fields and endpoints exist. |
| `public_disclosures_searchable_accessible` | implemented | Published disclosures are indexed/searchable, accessible, and now have stable item permalinks with freshness labels. |
| `missing_pending_expired_indicators` | implemented_partial | Compliance review reports missing/pending/expired states; UI/workflow polish remains. |
| `framework_registry_foundation` | implemented | Global ComplianceFramework registry and tenant-safe read endpoint are present. |
| `revision_history_and_evidence_timeline` | implemented | Authenticated tenant-scoped item timeline endpoint exposes retained versions, actor labels and evidence visibility summaries. |
| `evidence_freshness_and_replacement_policy` | implemented | Evidence mappings have review/expiry dates, replacement status/target, lifecycle endpoint, timeline classification and dashboard action summary. |

## Endpoint Inventory

- `GET /api/v1/disclosures/frameworks/` — Global compliance framework registry with tenant checklist counters (implemented)
- `GET /api/v1/disclosures/sections/` — Disclosure catalog sections (implemented)
- `GET /api/v1/disclosures/items/` — Tenant disclosure checklist (implemented)
- `GET /api/v1/disclosures/items/<id>/` — Tenant disclosure item detail (implemented)
- `GET /api/v1/disclosures/items/<id>/timeline/` — Authenticated tenant-scoped revision history and evidence timeline with evidence lifecycle classification (implemented)
- `GET/PATCH/PUT /api/v1/disclosures/items/<id>/evidence/<document_id>/lifecycle/` — View/update evidence review date, expiry date, replacement status and replacement target (implemented)
- `GET/PATCH/PUT/DELETE /api/v1/disclosures/items/<id>/assignment/` — View/update/clear owner and reviewer accountability (implemented)
- `GET /api/v1/disclosures/assigned-to-me/` — Current user's owned/review disclosure queue (implemented)
- `GET/POST /api/v1/disclosures/reminders/` — Dry-run-first assignment/review reminder evaluation and audit-only emit action (implemented)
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
- `GET /api/v1/public/<tenant>/disclosures/` — Anonymous public disclosure index with freshness labels and item permalinks (implemented)
- `GET /api/v1/public/<tenant>/disclosures/<code>/` — Anonymous public disclosure item permalink payload (implemented)

## Model Inventory

- `ComplianceFramework`: tenant-owned=False; important fields=code, name, framework_type, lifecycle_status, public_page_type_key, is_active, is_primary
- `DisclosureSection`: tenant-owned=False; important fields=framework, code, name, sequence, is_mandatory
- `DisclosureItemDefinition`: tenant-owned=False; important fields=section, code, title, is_mandatory, allow_not_applicable, expected_content_type
- `TenantDisclosureItem`: tenant-owned=True; important fields=tenant, definition, status, applicability_status, current_version, last_reviewed_at, next_review_due_at, assigned_owner_membership, assigned_reviewer_membership, owner_due_at, review_due_at, priority
- `TenantDisclosureVersion`: tenant-owned=True; important fields=item, tenant, version_number, content_body, structured_data, external_links, status, submitted_by, approved_by, published_by, published_at
- `TenantDisclosureDocument`: tenant-owned=True; important fields=tenant, version, file_asset, document_label, is_primary, evidence_review_due_at, evidence_expires_at, replacement_status, replaced_by, lifecycle_notes, lifecycle_updated_by, lifecycle_updated_at

## Recommended Next Packages

- P6 Part 10 - Compliance Admin UI Closeout for Assignment, Timeline and Evidence Lifecycle
- P7 Part 1 - Document Lifecycle Audit and Storage Safety Gap Map
- P9 notification transport for reminder delivery after operations design is ready
