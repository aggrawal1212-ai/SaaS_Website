from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any

from django.conf import settings
from django.db import connection
from django.utils import timezone

from apps.disclosures.catalog import COMPLIANCE_FRAMEWORKS, DISCLOSURE_ITEMS, DISCLOSURE_SECTIONS
from apps.disclosures.models import (
    ComplianceFramework,
    DisclosureItemDefinition,
    DisclosureSection,
    TenantDisclosureDocument,
    TenantDisclosureItem,
    TenantDisclosureVersion,
)
from apps.tenants.models import Tenant


@dataclass(frozen=True)
class ComplianceCapabilityExpectation:
    key: str
    status: str
    evidence: str
    gap: str
    next_action: str


# This inventory is intentionally source-code-grounded: it reports what exists
# now and what remains for the production P6 compliance engine. It does not
# mutate the disclosure catalog or tenant checklist.
CAPABILITY_EXPECTATIONS: tuple[ComplianceCapabilityExpectation, ...] = (
    ComplianceCapabilityExpectation(
        "ugc_catalog",
        "implemented",
        "DisclosureSection, DisclosureItemDefinition, disclosure catalog seed data",
        "Needs periodic legal/domain review against the latest UGC disclosure matrix.",
        "Add owner-reviewed catalog versioning in a later P6 package.",
    ),
    ComplianceCapabilityExpectation(
        "tenant_checklist",
        "implemented",
        "TenantDisclosureItem plus tenant-create signal and explicit checklist reconciliation endpoint",
        "Existing tenants can be repaired through a tenant-scoped POST endpoint; catalog legal/domain review still remains.",
        "Keep reconciliation as an explicit write action; do not call it from GET/read dashboard endpoints.",
    ),
    ComplianceCapabilityExpectation(
        "draft_submit_approve_publish_workflow",
        "implemented",
        "Draft, submit, request changes, approve and publish services and endpoints",
        "Workflow now has owner/reviewer assignment fields, tenant-scoped assignment endpoints, and audit-only reminder/escalation evaluation.",
        "Connect actual notification delivery after the notifications/operations transport is productionized.",
    ),
    ComplianceCapabilityExpectation(
        "not_applicable_governance",
        "implemented",
        "allow_not_applicable, applicability_status, reason-required service action",
        "No separate approval trail specifically for Not Applicable beyond audit event and item fields.",
        "Add stronger Not Applicable review metadata if institutions need formal approval records.",
    ),
    ComplianceCapabilityExpectation(
        "version_history",
        "implemented",
        "TenantDisclosureVersion rows are retained, archived published versions are preserved, and the authenticated item timeline endpoint exposes actor labels plus evidence summaries",
        "Timeline is backend/API-ready; dedicated admin UI polish can be added later if needed.",
        "Keep revision-history reads tenant-scoped and continue coordinating evidence replacement lifecycle with P7.",
    ),
    ComplianceCapabilityExpectation(
        "evidence_documents",
        "implemented",
        "TenantDisclosureDocument maps FileAsset to disclosure versions and now stores evidence review due date, expiry date, replacement status, replacement target and lifecycle audit metadata",
        "Evidence lifecycle is scoped to compliance evidence mappings; broader FileAsset versioning/storage governance remains P7 work.",
        "Use P7 to harden global document versioning, storage lifecycle, virus scanning and signed/private delivery.",
    ),
    ComplianceCapabilityExpectation(
        "public_disclosure_index",
        "implemented",
        "PublicDisclosureListView and PublicDisclosureDetailView expose only published/Not Applicable items, public FileAsset URLs, stable item permalinks, and freshness labels",
        "Public disclosure index is now permalink/freshness aware; richer public sorting/filtering can still be added later if needed.",
        "Keep public disclosure item URLs stable and include them in future sitemap/search refinements.",
    ),
    ComplianceCapabilityExpectation(
        "readiness_dashboard",
        "implemented_partial",
        "compliance_report, compliance_review, workflow_queue, and compliance dashboard payload endpoints",
        "Backend dashboard payload is hardened; dedicated P6 dashboard UI closeout still remains.",
        "Add dashboard workflow polish in a later P6 frontend package.",
    ),
    ComplianceCapabilityExpectation(
        "due_dates_and_review_calendar",
        "implemented_partial",
        "last_reviewed_at, next_review_due_at and expiry task scaffold",
        "Per-item owner/reviewer due dates are evaluated by a dry-run-first reminder policy with due-soon, overdue and escalation buckets.",
        "Add persisted reminder preferences and email/notification delivery in P9 operations.",
    ),
    ComplianceCapabilityExpectation(
        "assignment_and_responsible_roles",
        "implemented",
        "TenantDisclosureItem has assigned_owner_membership, assigned_reviewer_membership, due dates, priority, assignment endpoint, and assigned-to-me queue",
        "Assignment queues now feed dashboard and reminder/escalation policy payloads; dedicated per-item assignment editing UI remains.",
        "Add per-item assignment editing UI and notification transport in later packages.",
    ),
    ComplianceCapabilityExpectation(
        "multi_framework_registry",
        "implemented",
        "ComplianceFramework registry defines UGC as checklist-enabled and NAAC/NIRF/AISHE/IQAC as catalog-only framework rows",
        "Non-UGC frameworks intentionally do not create tenant checklist rows until their formal item catalogs are added.",
        "Use the framework registry as the foundation for later NAAC/NIRF/AISHE/IQAC checklist packages.",
    ),
    ComplianceCapabilityExpectation(
        "naac_nirf_aishe_iqac_modules",
        "implemented_partial",
        "Public renderers, page types, and catalog-only ComplianceFramework rows exist for IQAC, NAAC, NIRF, AISHE",
        "They are registered frameworks, not formal checklist engines like UGC disclosure items.",
        "Add dedicated framework item definitions after domain/compliance review for each framework.",
    ),
    ComplianceCapabilityExpectation(
        "public_link_validation",
        "implemented_partial",
        "P5 broken-link readiness validates public route/document references offline",
        "No scheduled crawler or live external URL checking is implemented.",
        "Move live link checks to P9 operations with safe timeout and SSRF controls.",
    ),
    ComplianceCapabilityExpectation(
        "audit_events",
        "implemented_partial",
        "Disclosure workflow calls audit.record for core actions",
        "Audit coverage should be reviewed for every future assignment/review reminder action.",
        "Maintain action-to-audit mapping as P6 expands.",
    ),
)

P6_ACCEPTANCE_CHECKS = (
    ("master_admin_status_at_glance", "implemented_partial", "compliance dashboard payload provides status cards; dedicated dashboard UX remains."),
    ("tenant_checklist_reconciliation", "implemented", "Tenant-scoped reconciliation plan and explicit POST repair endpoint are present."),
    ("ugc_disclosure_page_generated", "implemented", "Public disclosure API and public renderer are present."),
    ("items_assignable_to_subadmins", "implemented", "Tenant-scoped owner/reviewer assignment fields and endpoints exist."),
    ("public_disclosures_searchable_accessible", "implemented", "Published disclosures are indexed/searchable, accessible, and now have stable item permalinks with freshness labels."),
    ("missing_pending_expired_indicators", "implemented_partial", "Compliance review reports missing/pending/expired states; UI/workflow polish remains."),
    ("framework_registry_foundation", "implemented", "Global ComplianceFramework registry and tenant-safe read endpoint are present."),
    ("revision_history_and_evidence_timeline", "implemented", "Authenticated tenant-scoped item timeline endpoint exposes retained versions, actor labels and evidence visibility summaries."),
    ("evidence_freshness_and_replacement_policy", "implemented", "Evidence mappings have review/expiry dates, replacement status/target, lifecycle endpoint, timeline classification and dashboard action summary."),
)


def build_compliance_engine_inventory(*, tenant_slug: str | None = None) -> dict[str, Any]:
    database_ready = _database_tables_ready()
    tenant = None
    if tenant_slug and database_ready["tenants"]:
        tenant = Tenant.objects.filter(slug=tenant_slug).first()

    catalog = _catalog_inventory(database_ready=database_ready)
    models = _model_inventory()
    endpoints = _endpoint_inventory()
    static_files = _static_file_inventory()
    capabilities = [_capability_row(expectation) for expectation in CAPABILITY_EXPECTATIONS]
    tenant_inventory = _tenant_inventory(tenant) if tenant is not None else None

    gaps = [
        row
        for row in capabilities
        if row["status"] in {"missing", "implemented_partial"}
    ]
    blockers = [row for row in capabilities if row["status"] == "missing"]

    return {
        "phase": "P6",
        "part": "P6 Part 9 - Evidence Document Freshness and Replacement Policy",
        "generated_at": timezone.now(),
        "is_read_only": True,
        "database_ready": database_ready,
        "tenant_slug_requested": tenant_slug,
        "tenant_found": tenant is not None if tenant_slug else None,
        "catalog": catalog,
        "models": models,
        "endpoints": endpoints,
        "static_files": static_files,
        "tenant": tenant_inventory,
        "capabilities": capabilities,
        "acceptance_checks": [
            {"key": key, "status": status, "note": note}
            for key, status, note in P6_ACCEPTANCE_CHECKS
        ],
        "summary": {
            "capabilities_total": len(capabilities),
            "implemented": sum(1 for row in capabilities if row["status"] == "implemented"),
            "implemented_partial": sum(1 for row in capabilities if row["status"] == "implemented_partial"),
            "missing": sum(1 for row in capabilities if row["status"] == "missing"),
            "gap_count": len(gaps),
            "blocking_gap_count": len(blockers),
            "catalog_sections_expected": catalog["expected_sections_count"],
            "catalog_items_expected": catalog["expected_items_count"],
            "frameworks_expected": catalog["expected_frameworks_count"],
            "frameworks_seeded": catalog["seeded_frameworks_count"],
            "framework_registry_seeded_complete": catalog["is_framework_registry_complete"],
            "catalog_seeded_complete": catalog["is_seeded_catalog_complete"],
            "tenant_checklist_complete": tenant_inventory["checklist_complete"] if tenant_inventory else None,
        },
        "recommended_next_packages": [
            "P6 Part 10 - Compliance Admin UI Closeout for Assignment, Timeline and Evidence Lifecycle",
            "P7 Part 1 - Document Lifecycle Audit and Storage Safety Gap Map",
            "P9 notification transport for reminder delivery after operations design is ready",
        ],
    }


def render_markdown_inventory(inventory: dict[str, Any]) -> str:
    summary = inventory["summary"]
    lines: list[str] = [
        "# P6 Compliance and Disclosure Engine Audit",
        "",
        f"Generated at: `{inventory['generated_at']}`",
        "",
        "## Summary",
        "",
        f"- Part: {inventory['part']}",
        f"- Capabilities checked: {summary['capabilities_total']}",
        f"- Implemented: {summary['implemented']}",
        f"- Partially implemented: {summary['implemented_partial']}",
        f"- Missing: {summary['missing']}",
        f"- Blocking gaps: {summary['blocking_gap_count']}",
        f"- Catalog sections expected: {summary['catalog_sections_expected']}",
        f"- Catalog items expected: {summary['catalog_items_expected']}",
        f"- Frameworks expected: {summary['frameworks_expected']}",
        f"- Frameworks seeded: {summary['frameworks_seeded']}",
        f"- Framework registry seeded complete: {summary['framework_registry_seeded_complete']}",
        f"- Catalog seeded complete: {summary['catalog_seeded_complete']}",
    ]
    if inventory.get("tenant"):
        tenant = inventory["tenant"]
        lines.extend(
            [
                f"- Tenant checked: `{tenant['slug']}`",
                f"- Tenant checklist complete: {tenant['checklist_complete']}",
                f"- Tenant compliance percentage: {tenant['compliance_percentage']}%",
            ]
        )
    elif inventory.get("tenant_slug_requested"):
        lines.append(f"- Tenant checked: `{inventory['tenant_slug_requested']}` was not found")

    lines.extend(["", "## Capability Gap Map", ""])
    lines.append("| Capability | Status | Evidence | Gap | Next action |")
    lines.append("|---|---|---|---|---|")
    for row in inventory["capabilities"]:
        lines.append(
            f"| `{row['key']}` | {row['status']} | {row['evidence']} | {row['gap']} | {row['next_action']} |"
        )

    lines.extend(["", "## P6 Acceptance Checks", ""])
    lines.append("| Check | Status | Note |")
    lines.append("|---|---|---|")
    for row in inventory["acceptance_checks"]:
        lines.append(f"| `{row['key']}` | {row['status']} | {row['note']} |")

    lines.extend(["", "## Endpoint Inventory", ""])
    for endpoint in inventory["endpoints"]:
        lines.append(f"- `{endpoint['method']} {endpoint['path']}` — {endpoint['purpose']} ({endpoint['status']})")

    lines.extend(["", "## Model Inventory", ""])
    for model in inventory["models"]:
        lines.append(
            f"- `{model['model']}`: tenant-owned={model['tenant_owned']}; important fields={', '.join(model['important_fields'])}"
        )

    if inventory.get("tenant"):
        tenant = inventory["tenant"]
        lines.extend(["", "## Tenant Checklist Snapshot", ""])
        lines.append(f"- Total items: {tenant['total_items']}")
        lines.append(f"- Compliant items: {tenant['compliant_items']}")
        lines.append(f"- Critical missing mandatory items: {tenant['critical_missing_items']}")
        lines.append(f"- Review overdue items: {tenant['overdue_review_items']}")
        lines.append(f"- Review due soon items: {tenant['due_soon_review_items']}")
        if tenant["missing_item_codes"]:
            lines.append(f"- Missing checklist codes: {', '.join(tenant['missing_item_codes'])}")

    lines.extend(["", "## Recommended Next Packages", ""])
    for package in inventory["recommended_next_packages"]:
        lines.append(f"- {package}")

    return "\n".join(lines) + "\n"


def _catalog_inventory(*, database_ready: dict[str, bool]) -> dict[str, Any]:
    expected_framework_codes = [code for code, *_rest in COMPLIANCE_FRAMEWORKS]
    expected_section_codes = [code for code, _name, _sequence in DISCLOSURE_SECTIONS]
    expected_item_codes = [code for code, *_rest in DISCLOSURE_ITEMS]
    if not (
        database_ready["compliance_frameworks"]
        and database_ready["disclosure_sections"]
        and database_ready["disclosure_item_definitions"]
    ):
        return {
            "expected_frameworks_count": len(expected_framework_codes),
            "seeded_frameworks_count": 0,
            "expected_sections_count": len(expected_section_codes),
            "seeded_sections_count": 0,
            "expected_items_count": len(expected_item_codes),
            "seeded_items_count": 0,
            "missing_framework_codes": expected_framework_codes,
            "extra_framework_codes": [],
            "missing_section_codes": expected_section_codes,
            "extra_section_codes": [],
            "missing_item_codes": expected_item_codes,
            "extra_item_codes": [],
            "sections_without_framework_count": 0,
            "is_framework_registry_complete": False,
            "is_seeded_catalog_complete": False,
            "database_tables_available": False,
        }

    seeded_framework_codes = set(ComplianceFramework.objects.values_list("code", flat=True))
    seeded_section_codes = set(DisclosureSection.objects.values_list("code", flat=True))
    seeded_item_codes = set(DisclosureItemDefinition.objects.values_list("code", flat=True))
    return {
        "expected_frameworks_count": len(expected_framework_codes),
        "seeded_frameworks_count": len(seeded_framework_codes),
        "expected_sections_count": len(expected_section_codes),
        "seeded_sections_count": len(seeded_section_codes),
        "expected_items_count": len(expected_item_codes),
        "seeded_items_count": len(seeded_item_codes),
        "missing_framework_codes": [code for code in expected_framework_codes if code not in seeded_framework_codes],
        "extra_framework_codes": sorted(code for code in seeded_framework_codes if code not in expected_framework_codes),
        "missing_section_codes": [code for code in expected_section_codes if code not in seeded_section_codes],
        "extra_section_codes": sorted(code for code in seeded_section_codes if code not in expected_section_codes),
        "missing_item_codes": [code for code in expected_item_codes if code not in seeded_item_codes],
        "extra_item_codes": sorted(code for code in seeded_item_codes if code not in expected_item_codes),
        "sections_without_framework_count": DisclosureSection.objects.filter(framework__isnull=True).count(),
        "is_framework_registry_complete": all(code in seeded_framework_codes for code in expected_framework_codes),
        "is_seeded_catalog_complete": all(code in seeded_section_codes for code in expected_section_codes)
        and all(code in seeded_item_codes for code in expected_item_codes),
        "database_tables_available": True,
    }


def _model_inventory() -> list[dict[str, Any]]:
    return [
        {
            "model": "ComplianceFramework",
            "tenant_owned": False,
            "important_fields": [
                "code", "name", "framework_type", "lifecycle_status", "public_page_type_key",
                "is_active", "is_primary",
            ],
        },
        {
            "model": "DisclosureSection",
            "tenant_owned": False,
            "important_fields": ["framework", "code", "name", "sequence", "is_mandatory"],
        },
        {
            "model": "DisclosureItemDefinition",
            "tenant_owned": False,
            "important_fields": [
                "section", "code", "title", "is_mandatory", "allow_not_applicable", "expected_content_type",
            ],
        },
        {
            "model": "TenantDisclosureItem",
            "tenant_owned": True,
            "important_fields": [
                "tenant", "definition", "status", "applicability_status", "current_version",
                "last_reviewed_at", "next_review_due_at", "assigned_owner_membership",
                "assigned_reviewer_membership", "owner_due_at", "review_due_at", "priority",
            ],
        },
        {
            "model": "TenantDisclosureVersion",
            "tenant_owned": True,
            "important_fields": [
                "item", "tenant", "version_number", "content_body", "structured_data", "external_links",
                "status", "submitted_by", "approved_by", "published_by", "published_at",
            ],
        },
        {
            "model": "TenantDisclosureDocument",
            "tenant_owned": True,
            "important_fields": [
                "tenant", "version", "file_asset", "document_label", "is_primary",
                "evidence_review_due_at", "evidence_expires_at", "replacement_status",
                "replaced_by", "lifecycle_notes", "lifecycle_updated_by", "lifecycle_updated_at",
            ],
        },
    ]


def _endpoint_inventory() -> list[dict[str, str]]:
    return [
        {"method": "GET", "path": "/api/v1/disclosures/frameworks/", "purpose": "Global compliance framework registry with tenant checklist counters", "status": "implemented"},
        {"method": "GET", "path": "/api/v1/disclosures/sections/", "purpose": "Disclosure catalog sections", "status": "implemented"},
        {"method": "GET", "path": "/api/v1/disclosures/items/", "purpose": "Tenant disclosure checklist", "status": "implemented"},
        {"method": "GET", "path": "/api/v1/disclosures/items/<id>/", "purpose": "Tenant disclosure item detail", "status": "implemented"},
        {"method": "GET", "path": "/api/v1/disclosures/items/<id>/timeline/", "purpose": "Authenticated tenant-scoped revision history and evidence timeline with evidence lifecycle classification", "status": "implemented"},
        {"method": "GET/PATCH/PUT", "path": "/api/v1/disclosures/items/<id>/evidence/<document_id>/lifecycle/", "purpose": "View/update evidence review date, expiry date, replacement status and replacement target", "status": "implemented"},
        {"method": "GET/PATCH/PUT/DELETE", "path": "/api/v1/disclosures/items/<id>/assignment/", "purpose": "View/update/clear owner and reviewer accountability", "status": "implemented"},
        {"method": "GET", "path": "/api/v1/disclosures/assigned-to-me/", "purpose": "Current user's owned/review disclosure queue", "status": "implemented"},
        {"method": "GET/POST", "path": "/api/v1/disclosures/reminders/", "purpose": "Dry-run-first assignment/review reminder evaluation and audit-only emit action", "status": "implemented"},
        {"method": "PATCH/PUT", "path": "/api/v1/disclosures/items/<id>/draft/", "purpose": "Create/update draft evidence content", "status": "implemented"},
        {"method": "POST", "path": "/api/v1/disclosures/items/<id>/draft/documents/", "purpose": "Attach tenant-owned document to draft", "status": "implemented"},
        {"method": "POST", "path": "/api/v1/disclosures/items/<id>/submit/", "purpose": "Submit draft for review", "status": "implemented"},
        {"method": "POST", "path": "/api/v1/disclosures/items/<id>/request-changes/", "purpose": "Reviewer requests changes", "status": "implemented"},
        {"method": "POST", "path": "/api/v1/disclosures/items/<id>/approve/", "purpose": "Reviewer approves submitted version", "status": "implemented"},
        {"method": "POST", "path": "/api/v1/disclosures/items/<id>/publish/", "purpose": "Publish approved version", "status": "implemented"},
        {"method": "POST", "path": "/api/v1/disclosures/items/<id>/mark-not-applicable/", "purpose": "Mark allowed item Not Applicable with reason", "status": "implemented"},
        {"method": "POST", "path": "/api/v1/disclosures/items/<id>/reopen-applicable/", "purpose": "Reopen a Not Applicable item", "status": "implemented"},
        {"method": "GET", "path": "/api/v1/disclosures/workflow-queue/", "purpose": "Dashboard workflow buckets", "status": "implemented"},
        {"method": "GET", "path": "/api/v1/disclosures/compliance-report/", "purpose": "Basic compliance percentage", "status": "implemented"},
        {"method": "GET", "path": "/api/v1/disclosures/compliance-review/", "purpose": "Detailed readiness-style compliance review", "status": "implemented"},
        {"method": "GET", "path": "/api/v1/disclosures/dashboard/", "purpose": "Frontend-friendly compliance dashboard cards, queues, and reconciliation summary", "status": "implemented"},
        {"method": "GET", "path": "/api/v1/disclosures/checklist/reconcile/", "purpose": "Preview missing tenant checklist rows without mutating data", "status": "implemented"},
        {"method": "POST", "path": "/api/v1/disclosures/checklist/reconcile/", "purpose": "Explicit tenant-scoped checklist repair action", "status": "implemented"},
        {"method": "GET", "path": "/api/v1/public/<tenant>/disclosures/", "purpose": "Anonymous public disclosure index with freshness labels and item permalinks", "status": "implemented"},
        {"method": "GET", "path": "/api/v1/public/<tenant>/disclosures/<code>/", "purpose": "Anonymous public disclosure item permalink payload", "status": "implemented"},
    ]


def _static_file_inventory() -> dict[str, Any]:
    web_root = settings.BASE_DIR.parent / "web"
    frontend_files = {
        "public_disclosure_page": web_root / "src/app/[tenantSlug]/disclosures/page.tsx",
        "public_disclosure_detail_page": web_root / "src/app/[tenantSlug]/disclosures/[code]/page.tsx",
        "public_disclosure_item_card": web_root / "src/components/public-site/PublicDisclosureItemCard.tsx",
        "structured_page_renderer": web_root / "src/app/[tenantSlug]/pages/[slug]/page.tsx",
        "public_search_page": web_root / "src/app/[tenantSlug]/search/page.tsx",
    }
    return {
        key: {"path": _display_path(path), "exists": path.exists()}
        for key, path in frontend_files.items()
    }


def _tenant_inventory(tenant: Tenant) -> dict[str, Any]:
    expected_item_codes = [code for code, *_rest in DISCLOSURE_ITEMS]
    items = list(
        TenantDisclosureItem.objects.for_tenant(tenant)
        .select_related("definition__section", "current_version")
        .prefetch_related("versions", "current_version__documents")
    )
    item_codes = {item.definition.code for item in items}
    status_counts = {status: 0 for status, _label in TenantDisclosureItem.Status.choices}
    compliant_statuses = {
        TenantDisclosureItem.Status.PUBLISHED,
        TenantDisclosureItem.Status.NOT_APPLICABLE,
    }
    compliant = 0
    critical_missing = 0
    overdue = 0
    due_soon = 0
    now = timezone.now()
    due_soon_cutoff = now + timedelta(days=30)
    versions_count = 0
    documents_count = 0
    evidence_action_required_count = 0
    evidence_expired_count = 0
    evidence_replacement_recommended_count = 0

    for item in items:
        status_counts[item.status] += 1
        if item.status in compliant_statuses:
            compliant += 1
        elif item.definition.is_mandatory:
            critical_missing += 1
        if item.next_review_due_at:
            if item.next_review_due_at < now:
                overdue += 1
            elif item.next_review_due_at <= due_soon_cutoff:
                due_soon += 1
        versions_count += len(list(item.versions.all()))
        if item.current_version_id:
            current_documents = list(item.current_version.documents.all())
            documents_count += len(current_documents)
            for document in current_documents:
                from apps.disclosures.services import evidence_document_lifecycle

                lifecycle = evidence_document_lifecycle(document)
                if lifecycle["severity"] in {"warning", "critical"} and lifecycle["status"] not in {"superseded", "archived"}:
                    evidence_action_required_count += 1
                if lifecycle["status"] == "expired":
                    evidence_expired_count += 1
                if lifecycle["replacement_recommended"]:
                    evidence_replacement_recommended_count += 1

    return {
        "id": str(tenant.id),
        "slug": tenant.slug,
        "name": tenant.name,
        "total_items": len(items),
        "status_counts": status_counts,
        "compliant_items": compliant,
        "critical_missing_items": critical_missing,
        "overdue_review_items": overdue,
        "due_soon_review_items": due_soon,
        "versions_count": versions_count,
        "current_public_documents_count": documents_count,
        "evidence_action_required_documents": evidence_action_required_count,
        "evidence_expired_documents": evidence_expired_count,
        "evidence_replacement_recommended_documents": evidence_replacement_recommended_count,
        "compliance_percentage": round((compliant / len(items)) * 100, 2) if items else 0.0,
        "missing_item_codes": [code for code in expected_item_codes if code not in item_codes],
        "extra_item_codes": sorted(code for code in item_codes if code not in expected_item_codes),
        "checklist_complete": all(code in item_codes for code in expected_item_codes),
    }


def _capability_row(expectation: ComplianceCapabilityExpectation) -> dict[str, str]:
    return {
        "key": expectation.key,
        "status": expectation.status,
        "evidence": expectation.evidence,
        "gap": expectation.gap,
        "next_action": expectation.next_action,
    }


def _database_tables_ready() -> dict[str, bool]:
    existing = set(connection.introspection.table_names())
    return {
        "compliance_frameworks": ComplianceFramework._meta.db_table in existing,
        "disclosure_sections": DisclosureSection._meta.db_table in existing,
        "disclosure_item_definitions": DisclosureItemDefinition._meta.db_table in existing,
        "tenant_disclosure_items": TenantDisclosureItem._meta.db_table in existing,
        "tenant_disclosure_versions": TenantDisclosureVersion._meta.db_table in existing,
        "tenant_disclosure_documents": TenantDisclosureDocument._meta.db_table in existing,
        "tenants": Tenant._meta.db_table in existing,
    }


def _display_path(path: Path) -> str:
    root = settings.BASE_DIR.parent.parent
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)
