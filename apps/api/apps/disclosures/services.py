"""UGC disclosure workflow (project plan section 9.1).

checklist -> draft -> submit -> review -> approve -> publish -> public site.
"""
from collections import defaultdict
from datetime import timedelta

from django.db import models
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit.services import record

from .catalog import (
    COMPLIANCE_FRAMEWORKS,
    DEFAULT_DISCLOSURE_FRAMEWORK_CODE,
    DISCLOSURE_ITEMS,
    DISCLOSURE_SECTIONS,
)
from .models import (
    ComplianceFramework,
    DisclosureItemDefinition,
    DisclosureSection,
    TenantDisclosureItem,
    TenantDisclosureDocument,
    TenantDisclosureVersion,
)

ItemStatus = TenantDisclosureItem.Status
VersionStatus = TenantDisclosureVersion.Status

EDITABLE_FIELDS = ["title", "content_body", "structured_data", "external_links", "change_summary"]
COMPLIANT_ITEM_STATUSES = {ItemStatus.PUBLISHED, ItemStatus.NOT_APPLICABLE}
ATTENTION_STATUSES = {
    ItemStatus.NOT_STARTED,
    ItemStatus.DRAFT,
    ItemStatus.UNDER_REVIEW,
    ItemStatus.CHANGES_REQUESTED,
    ItemStatus.APPROVED,
    ItemStatus.EXPIRED,
}
WORKFLOW_QUEUE_STATUSES = [
    ItemStatus.NOT_STARTED,
    ItemStatus.DRAFT,
    ItemStatus.CHANGES_REQUESTED,
    ItemStatus.UNDER_REVIEW,
    ItemStatus.APPROVED,
    ItemStatus.EXPIRED,
]
REVIEW_CYCLE_DAYS = 365
BLOCKED_FOR_EDIT_STATUSES = {ItemStatus.UNDER_REVIEW, ItemStatus.APPROVED}
REMINDER_DUE_SOON_DAYS = 7
REVIEW_REMINDER_DUE_SOON_DAYS = 30
ESCALATION_AFTER_OVERDUE_DAYS = 3
EVIDENCE_REVIEW_DUE_SOON_DAYS = 30
EVIDENCE_EXPIRY_DUE_SOON_DAYS = 30
OWNER_ACTION_STATUSES = {
    ItemStatus.NOT_STARTED,
    ItemStatus.DRAFT,
    ItemStatus.CHANGES_REQUESTED,
    ItemStatus.EXPIRED,
}
REVIEWER_ACTION_STATUSES = {ItemStatus.UNDER_REVIEW, ItemStatus.APPROVED}
REMINDER_ACTIVE_STATUSES = OWNER_ACTION_STATUSES | REVIEWER_ACTION_STATUSES


def seed_compliance_frameworks():
    """Seed global compliance framework registry.

    This is an explicit write helper for seed commands/migrations only. GET/read
    endpoints must never call it. UGC remains the only checklist-enabled
    framework until additional framework item catalogs are implemented.
    """
    frameworks = {}
    for (
        code,
        name,
        short_name,
        description,
        framework_type,
        authority_name,
        source_url,
        public_page_type_key,
        lifecycle_status,
        sequence,
        is_primary,
    ) in COMPLIANCE_FRAMEWORKS:
        framework, _created = ComplianceFramework.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "short_name": short_name,
                "description": description,
                "framework_type": framework_type,
                "authority_name": authority_name,
                "source_url": source_url,
                "public_page_type_key": public_page_type_key,
                "lifecycle_status": lifecycle_status,
                "sequence": sequence,
                "is_active": True,
                "is_primary": is_primary,
            },
        )
        frameworks[code] = framework
    return frameworks


def compliance_framework_registry(tenant):
    """Return read-only framework registry rows with tenant checklist counters."""
    compliant_statuses = {ItemStatus.PUBLISHED, ItemStatus.NOT_APPLICABLE}
    frameworks = list(
        ComplianceFramework.objects.filter(is_active=True)
        .annotate(
            sections_count=models.Count("sections", distinct=True),
            item_definitions_count=models.Count("sections__item_definitions", distinct=True),
        )
        .order_by("sequence", "name")
    )

    tenant_counts = {str(framework.id): {"total": 0, "compliant": 0} for framework in frameworks}
    rows = (
        TenantDisclosureItem.objects.for_tenant(tenant)
        .filter(definition__section__framework__isnull=False)
        .values("definition__section__framework_id", "status")
        .annotate(count=models.Count("id"))
    )
    for row in rows:
        key = str(row["definition__section__framework_id"])
        if key not in tenant_counts:
            continue
        tenant_counts[key]["total"] += row["count"]
        if row["status"] in compliant_statuses:
            tenant_counts[key]["compliant"] += row["count"]

    for framework in frameworks:
        counts = tenant_counts[str(framework.id)]
        framework.tenant_items_count = counts["total"]
        framework.tenant_compliant_items_count = counts["compliant"]
        framework.tenant_missing_items_count = max(
            getattr(framework, "item_definitions_count", 0) - counts["total"],
            0,
        )
    return frameworks


def ensure_checklist(tenant):
    """Create the tenant's checklist from the global UGC catalog. Idempotent.

    This helper is used by explicit seeding/create flows only. Dashboard and
    other GET/read endpoints must call ``catalog_coverage`` or
    ``checklist_reconciliation_plan`` instead so SQLite/local reads never write
    catalog rows.
    """
    return reconcile_tenant_checklist(tenant, actor=None, dry_run=False)


def checklist_reconciliation_plan(tenant):
    """Return tenant checklist reconciliation data without mutating state."""
    expected_definitions = list(
        DisclosureItemDefinition.objects.select_related("section", "section__framework")
        .filter(section__framework__lifecycle_status=ComplianceFramework.LifecycleStatus.CHECKLIST_ENABLED)
        .order_by("section__sequence", "sequence")
    )
    existing_definition_ids = set(
        TenantDisclosureItem.objects.for_tenant(tenant).values_list("definition_id", flat=True)
    )
    missing = [
        _definition_reconciliation_row(definition)
        for definition in expected_definitions
        if definition.id not in existing_definition_ids
    ]
    extra_codes = sorted(
        TenantDisclosureItem.objects.for_tenant(tenant)
        .exclude(definition__code__in=[definition.code for definition in expected_definitions])
        .values_list("definition__code", flat=True)
    )
    return {
        "tenant": {"id": str(tenant.id), "slug": tenant.slug, "name": tenant.name},
        "expected_items_count": len(expected_definitions),
        "existing_items_count": len(existing_definition_ids),
        "missing_items_count": len(missing),
        "extra_items_count": len(extra_codes),
        "missing_items": missing,
        "missing_item_codes": [row["code"] for row in missing],
        "extra_item_codes": extra_codes,
        "is_complete": not missing,
        "can_reconcile": bool(missing),
    }


def reconcile_tenant_checklist(tenant, *, actor=None, dry_run=False, request=None):
    """Create missing tenant checklist rows and return a reconciliation report.

    Only tenant-owned ``TenantDisclosureItem`` rows are created. Global catalog
    seeding remains the responsibility of seed commands/migrations.
    """
    before = checklist_reconciliation_plan(tenant)
    created_codes = []

    if not dry_run:
        for row in before["missing_items"]:
            definition = DisclosureItemDefinition.objects.get(code=row["code"])
            _item, created = TenantDisclosureItem.objects.get_or_create(
                tenant=tenant,
                definition=definition,
            )
            if created:
                created_codes.append(definition.code)

    after = checklist_reconciliation_plan(tenant) if not dry_run else before
    report = {
        "dry_run": bool(dry_run),
        "before": before,
        "after": after,
        "created_items_count": len(created_codes),
        "created_item_codes": created_codes,
        "repaired": bool(created_codes),
    }
    if created_codes:
        record(
            "disclosure.checklist_reconciled",
            tenant=tenant,
            actor=actor,
            after={"created_item_codes": created_codes, "created_items_count": len(created_codes)},
            request=request,
        )
    return report



def update_assignment(item, actor, data, request=None):
    """Update disclosure owner/reviewer accountability for a tenant item.

    Membership references are deliberately resolved through the item tenant so a
    direct UUID from another institution cannot be assigned. Omitted fields are
    left unchanged; explicit null clears membership/due-date fields.
    """
    before = disclosure_assignment_payload(item)
    changed_fields = []

    membership_fields = {
        "assigned_owner_membership_id": "assigned_owner_membership",
        "assigned_reviewer_membership_id": "assigned_reviewer_membership",
    }
    for input_key, model_field in membership_fields.items():
        if input_key not in data:
            continue
        membership_id = data[input_key]
        membership = _tenant_active_membership(item.tenant, membership_id) if membership_id else None
        setattr(item, model_field, membership)
        changed_fields.append(model_field)

    scalar_fields = ["owner_due_at", "review_due_at", "priority", "assignment_notes"]
    for field in scalar_fields:
        if field in data:
            value = data[field]
            if field == "assignment_notes":
                value = (value or "").strip()
            setattr(item, field, value)
            changed_fields.append(field)

    if not changed_fields:
        return item

    now = timezone.now()
    item.assignment_updated_by = actor if getattr(actor, "is_authenticated", False) else None
    item.assignment_updated_at = now
    item.save(update_fields=[*changed_fields, "assignment_updated_by", "assignment_updated_at", "updated_at"])

    # Reload so serializer/service rows have user labels without additional DB surprises.
    item = (
        TenantDisclosureItem.objects.for_tenant(item.tenant)
        .select_related(
            "definition__section",
            "current_version",
            "assigned_owner_membership__user",
            "assigned_reviewer_membership__user",
            "assignment_updated_by",
        )
        .get(pk=item.pk)
    )
    record(
        "disclosure.assignment_updated",
        tenant=item.tenant,
        actor=actor,
        obj=item,
        before=before,
        after=disclosure_assignment_payload(item),
        request=request,
    )
    return item


def clear_assignment(item, actor, request=None):
    return update_assignment(
        item,
        actor,
        {
            "assigned_owner_membership_id": None,
            "assigned_reviewer_membership_id": None,
            "owner_due_at": None,
            "review_due_at": None,
            "priority": TenantDisclosureItem.Priority.NORMAL,
            "assignment_notes": "",
        },
        request=request,
    )


def assigned_to_user(tenant, user):
    """Return disclosure items assigned to the active membership of this user."""
    from apps.accounts.models import TenantUserMembership

    membership = TenantUserMembership.objects.filter(
        tenant=tenant, user=user, status=TenantUserMembership.Status.ACTIVE
    ).first()
    if membership is None:
        return {
            "membership": None,
            "summary": {"owned_items": 0, "review_items": 0, "total_unique_items": 0},
            "owned_items": [],
            "review_items": [],
        }

    queryset = (
        TenantDisclosureItem.objects.for_tenant(tenant)
        .filter(
            models.Q(assigned_owner_membership=membership)
            | models.Q(assigned_reviewer_membership=membership)
        )
        .select_related(
            "definition__section",
            "current_version",
            "assigned_owner_membership__user",
            "assigned_reviewer_membership__user",
        )
        .order_by("definition__section__sequence", "definition__sequence")
    )
    owned = []
    reviews = []
    for item in queryset:
        row = _item_review_row(item)
        if item.assigned_owner_membership_id == membership.id:
            owned.append(row)
        if item.assigned_reviewer_membership_id == membership.id:
            reviews.append(row)
    return {
        "membership": _membership_payload(membership),
        "summary": {
            "owned_items": len(owned),
            "review_items": len(reviews),
            "total_unique_items": queryset.count(),
        },
        "owned_items": owned,
        "review_items": reviews,
    }



def compliance_reminder_policy():
    """Return the fixed local-first reminder policy used by P6 Part 7.

    This policy does not send email. It classifies owner, reviewer and public
    review-cycle risks so UI, management commands and later notification
    transport can consume one deterministic payload.
    """
    return {
        "owner_due_soon_days": REMINDER_DUE_SOON_DAYS,
        "reviewer_due_soon_days": REMINDER_DUE_SOON_DAYS,
        "public_review_due_soon_days": REVIEW_REMINDER_DUE_SOON_DAYS,
        "escalation_after_overdue_days": ESCALATION_AFTER_OVERDUE_DAYS,
        "transport": "audit_only",
        "email_delivery_enabled": False,
        "notes": [
            "Owner and reviewer due dates create reminder rows only while an item still needs that role's action.",
            "Public review-cycle reminders are based on next_review_due_at for published or Not Applicable items.",
            "Emit mode records one audit event for the report; actual email/notification delivery belongs to the notifications/operations phase.",
        ],
    }


def compliance_reminder_report(tenant, *, actor=None, emit=False, request=None):
    """Return tenant-scoped disclosure reminders and escalation candidates.

    The report is deterministic and read-only unless ``emit=True``. Emitting does
    not send email; it records a single audit event so local-first pilots can
    prove that reminder evaluation happened without introducing an incomplete
    notification transport.
    """
    now = timezone.now()
    owner_cutoff = now + timedelta(days=REMINDER_DUE_SOON_DAYS)
    reviewer_cutoff = now + timedelta(days=REMINDER_DUE_SOON_DAYS)
    review_cutoff = now + timedelta(days=REVIEW_REMINDER_DUE_SOON_DAYS)
    escalation_cutoff = now - timedelta(days=ESCALATION_AFTER_OVERDUE_DAYS)

    buckets = {
        "owner_overdue": [],
        "owner_due_soon": [],
        "reviewer_overdue": [],
        "reviewer_due_soon": [],
        "public_review_overdue": [],
        "public_review_due_soon": [],
        "unassigned_mandatory": [],
        "missing_reviewer": [],
    }
    escalations = []

    items = list(
        TenantDisclosureItem.objects.for_tenant(tenant)
        .select_related(
            "definition__section",
            "current_version",
            "assigned_owner_membership__user",
            "assigned_reviewer_membership__user",
            "assignment_updated_by",
        )
        .order_by("definition__section__sequence", "definition__sequence")
    )

    for item in items:
        if item.definition.is_mandatory and item.status not in COMPLIANT_ITEM_STATUSES and not item.assigned_owner_membership_id:
            row = _reminder_row(item, kind="unassigned_mandatory", now=now, due_at=None, recipient=None)
            buckets["unassigned_mandatory"].append(row)
            escalations.append(_escalation_row(row, reason="Mandatory disclosure has no responsible owner."))

        if item.status == ItemStatus.UNDER_REVIEW and not item.assigned_reviewer_membership_id:
            row = _reminder_row(item, kind="missing_reviewer", now=now, due_at=None, recipient=None)
            buckets["missing_reviewer"].append(row)
            escalations.append(_escalation_row(row, reason="Disclosure is under review but has no reviewer assigned."))

        if item.assigned_owner_membership_id and item.owner_due_at and item.status in OWNER_ACTION_STATUSES:
            row = _reminder_row(
                item,
                kind="owner_due",
                now=now,
                due_at=item.owner_due_at,
                recipient=item.assigned_owner_membership,
            )
            if item.owner_due_at < now:
                buckets["owner_overdue"].append(row)
                if item.owner_due_at <= escalation_cutoff or item.priority in {TenantDisclosureItem.Priority.HIGH, TenantDisclosureItem.Priority.CRITICAL}:
                    escalations.append(_escalation_row(row, reason="Owner due date is overdue."))
            elif item.owner_due_at <= owner_cutoff:
                buckets["owner_due_soon"].append(row)

        if item.assigned_reviewer_membership_id and item.review_due_at and item.status in REVIEWER_ACTION_STATUSES:
            row = _reminder_row(
                item,
                kind="reviewer_due",
                now=now,
                due_at=item.review_due_at,
                recipient=item.assigned_reviewer_membership,
            )
            if item.review_due_at < now:
                buckets["reviewer_overdue"].append(row)
                if item.review_due_at <= escalation_cutoff or item.priority in {TenantDisclosureItem.Priority.HIGH, TenantDisclosureItem.Priority.CRITICAL}:
                    escalations.append(_escalation_row(row, reason="Reviewer due date is overdue."))
            elif item.review_due_at <= reviewer_cutoff:
                buckets["reviewer_due_soon"].append(row)

        if item.next_review_due_at and item.status in COMPLIANT_ITEM_STATUSES:
            row = _reminder_row(
                item,
                kind="public_review_cycle",
                now=now,
                due_at=item.next_review_due_at,
                recipient=item.assigned_owner_membership or item.assigned_reviewer_membership,
            )
            if item.next_review_due_at < now:
                buckets["public_review_overdue"].append(row)
                if item.next_review_due_at <= escalation_cutoff or item.priority in {TenantDisclosureItem.Priority.HIGH, TenantDisclosureItem.Priority.CRITICAL}:
                    escalations.append(_escalation_row(row, reason="Published/Not Applicable disclosure review date is overdue."))
            elif item.next_review_due_at <= review_cutoff:
                buckets["public_review_due_soon"].append(row)

    summary = {key: len(value) for key, value in buckets.items()}
    summary.update(
        {
            "total_reminders": sum(
                len(buckets[key])
                for key in (
                    "owner_overdue",
                    "owner_due_soon",
                    "reviewer_overdue",
                    "reviewer_due_soon",
                    "public_review_overdue",
                    "public_review_due_soon",
                )
            ),
            "total_escalations": len(escalations),
            "critical_escalations": sum(1 for item in escalations if item["severity"] == "critical"),
        }
    )
    payload = {
        "tenant": {"id": str(tenant.id), "slug": tenant.slug, "name": tenant.name},
        "generated_at": now,
        "dry_run": not emit,
        "email_delivery_enabled": False,
        "transport": "audit_only",
        "policy": compliance_reminder_policy(),
        "summary": summary,
        "buckets": buckets,
        "escalations": escalations[:50],
        "admin_escalation_recipients": _tenant_admin_recipients(tenant),
        "emitted": bool(emit),
    }
    if emit:
        record(
            "disclosure.reminder_report_emitted",
            tenant=tenant,
            actor=actor,
            before=None,
            after={"summary": summary, "transport": "audit_only"},
            request=request,
        )
    return payload


def _reminder_row(item, *, kind, now, due_at, recipient):
    days_until_due = None
    days_overdue = None
    if due_at:
        delta_days = int((due_at - now).total_seconds() // 86400)
        if due_at < now:
            days_overdue = abs(delta_days)
        else:
            days_until_due = delta_days
    return {
        "id": str(item.id),
        "code": item.definition.code,
        "title": item.definition.title,
        "section": item.definition.section.code,
        "section_name": item.definition.section.name,
        "status": item.status,
        "priority": item.priority,
        "kind": kind,
        "due_at": due_at,
        "days_until_due": days_until_due,
        "days_overdue": days_overdue,
        "assigned_owner": _membership_payload(item.assigned_owner_membership),
        "assigned_reviewer": _membership_payload(item.assigned_reviewer_membership),
        "recipient": _membership_payload(recipient),
        "owner_due_at": item.owner_due_at,
        "review_due_at": item.review_due_at,
        "next_review_due_at": item.next_review_due_at,
    }


def _escalation_row(row, *, reason):
    priority = row.get("priority") or TenantDisclosureItem.Priority.NORMAL
    days_overdue = row.get("days_overdue") or 0
    severity = "critical" if priority == TenantDisclosureItem.Priority.CRITICAL or days_overdue >= ESCALATION_AFTER_OVERDUE_DAYS else "warning"
    return {
        **row,
        "reason": reason,
        "severity": severity,
        "suggested_action": _escalation_suggested_action(row),
    }


def _escalation_suggested_action(row):
    kind = row.get("kind")
    if kind == "unassigned_mandatory":
        return "Assign an owner and set an owner due date."
    if kind == "missing_reviewer":
        return "Assign a reviewer before continuing the review workflow."
    if kind == "owner_due":
        return "Ask the owner to update the draft evidence or reassign the item."
    if kind == "reviewer_due":
        return "Ask the reviewer to approve or request changes."
    if kind == "public_review_cycle":
        return "Review the public disclosure evidence and publish an updated version if needed."
    return "Review the disclosure assignment and due date."


def _tenant_admin_recipients(tenant):
    from apps.accounts.models import TenantUserMembership

    memberships = (
        TenantUserMembership.objects.for_tenant(tenant)
        .filter(status=TenantUserMembership.Status.ACTIVE, membership_roles__role__code="TENANT_ADMIN")
        .select_related("user")
        .distinct()
        .order_by("user__email")
    )
    return [_membership_payload(membership) for membership in memberships]

def _tenant_active_membership(tenant, membership_id):
    from apps.accounts.models import TenantUserMembership

    membership = TenantUserMembership.objects.filter(
        pk=membership_id, tenant=tenant, status=TenantUserMembership.Status.ACTIVE
    ).select_related("user").first()
    if membership is None:
        raise ValidationError({"membership": "Active membership not found for this institution."})
    return membership


def _membership_payload(membership):
    if membership is None:
        return None
    user = membership.user
    return {
        "id": str(membership.id),
        "user_id": str(user.id),
        "label": user.full_name or user.email,
        "email": user.email,
        "designation": membership.designation or membership.get_membership_type_display(),
        "membership_type": membership.membership_type,
        "status": membership.status,
    }


def disclosure_assignment_payload(item):
    return {
        "assigned_owner": _membership_payload(item.assigned_owner_membership),
        "assigned_reviewer": _membership_payload(item.assigned_reviewer_membership),
        "owner_due_at": item.owner_due_at,
        "review_due_at": item.review_due_at,
        "priority": item.priority,
        "assignment_notes": item.assignment_notes,
        "assignment_updated_at": item.assignment_updated_at,
        "assignment_updated_by": (
            {
                "id": str(item.assignment_updated_by_id),
                "label": item.assignment_updated_by.full_name or item.assignment_updated_by.email,
                "email": item.assignment_updated_by.email,
            }
            if item.assignment_updated_by_id and item.assignment_updated_by
            else None
        ),
    }

def _definition_reconciliation_row(definition):
    return {
        "id": str(definition.id),
        "code": definition.code,
        "title": definition.title,
        "section": definition.section.code,
        "section_name": definition.section.name,
        "sequence": definition.sequence,
        "is_mandatory": definition.is_mandatory,
        "allow_not_applicable": definition.allow_not_applicable,
        "expected_content_type": definition.expected_content_type,
    }


def upsert_draft(item, user, data, request=None):
    if item.applicability_status == TenantDisclosureItem.Applicability.NOT_APPLICABLE:
        raise ValidationError("This item is marked Not Applicable. Reopen it before editing.")
    if item.status in BLOCKED_FOR_EDIT_STATUSES:
        raise ValidationError(
            f"This item is {item.status.replace('_', ' ')}. Complete the review action before editing."
        )

    version = item.versions.filter(status=VersionStatus.DRAFT).first()
    if version is None:
        last = item.versions.first()  # ordering is -version_number
        version = TenantDisclosureVersion(
            item=item,
            tenant=item.tenant,
            version_number=(last.version_number + 1) if last else 1,
        )
    for field in EDITABLE_FIELDS:
        if field in data:
            setattr(version, field, data[field])
    version.save()

    if item.status in (ItemStatus.NOT_STARTED, ItemStatus.CHANGES_REQUESTED, ItemStatus.EXPIRED):
        item.status = ItemStatus.DRAFT
        item.save(update_fields=["status", "updated_at"])

    record("disclosure.draft_saved", tenant=item.tenant, actor=user, obj=item, request=request)
    return version


def submit(item, user, request=None):
    if item.applicability_status == TenantDisclosureItem.Applicability.NOT_APPLICABLE:
        raise ValidationError("This item is marked Not Applicable. Reopen it before submitting.")
    if item.status in (ItemStatus.UNDER_REVIEW, ItemStatus.APPROVED):
        raise ValidationError(f"This item is already {item.status.replace('_', ' ')}.")

    version = item.versions.filter(status=VersionStatus.DRAFT).first()
    if version is None:
        raise ValidationError("No draft version to submit.")
    missing = missing_content_requirements(version)
    if missing:
        raise ValidationError({"content": missing})

    version.status = VersionStatus.SUBMITTED
    version.submitted_by = user
    version.submitted_at = timezone.now()
    version.save(update_fields=["status", "submitted_by", "submitted_at", "updated_at"])

    item.status = ItemStatus.UNDER_REVIEW
    item.save(update_fields=["status", "updated_at"])
    record("disclosure.submitted", tenant=item.tenant, actor=user, obj=item, request=request)
    return item


def request_changes(item, user, remarks="", request=None):
    if item.status != ItemStatus.UNDER_REVIEW:
        raise ValidationError("Only under-review disclosure items can be sent back for changes.")
    if not remarks or not remarks.strip():
        raise ValidationError("Review remarks are required when requesting changes.")

    version = item.versions.filter(status=VersionStatus.SUBMITTED).first()
    if version is None:
        raise ValidationError("No submitted version to review.")
    version.status = VersionStatus.DRAFT
    version.change_summary = remarks.strip()
    version.save(update_fields=["status", "change_summary", "updated_at"])

    item.status = ItemStatus.CHANGES_REQUESTED
    item.save(update_fields=["status", "updated_at"])
    record("disclosure.changes_requested", tenant=item.tenant, actor=user, obj=item, request=request)
    return item


def approve(item, user, request=None):
    if item.status != ItemStatus.UNDER_REVIEW:
        raise ValidationError("Only under-review disclosure items can be approved.")

    version = item.versions.filter(status=VersionStatus.SUBMITTED).first()
    if version is None:
        raise ValidationError("No submitted version to approve.")
    missing = missing_content_requirements(version)
    if missing:
        raise ValidationError({"content": missing})

    version.status = VersionStatus.APPROVED
    version.approved_by = user
    version.approved_at = timezone.now()
    version.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])

    item.status = ItemStatus.APPROVED
    item.save(update_fields=["status", "updated_at"])
    record("disclosure.approved", tenant=item.tenant, actor=user, obj=item, request=request)
    return item


def publish(item, user, request=None):
    if item.status != ItemStatus.APPROVED:
        raise ValidationError("Only approved disclosure items can be published.")

    version = item.versions.filter(status=VersionStatus.APPROVED).first()
    if version is None:
        raise ValidationError("No approved version to publish.")
    missing = missing_content_requirements(version)
    if missing:
        raise ValidationError({"content": missing})

    # Keep older published versions for audit/history (plan section 9.4).
    item.versions.filter(status=VersionStatus.PUBLISHED).update(status=VersionStatus.ARCHIVED)

    now = timezone.now()
    version.status = VersionStatus.PUBLISHED
    version.published_by = user
    version.published_at = now
    version.save(update_fields=["status", "published_by", "published_at", "updated_at"])

    item.status = ItemStatus.PUBLISHED
    item.current_version = version
    item.last_reviewed_at = now
    item.next_review_due_at = now + timedelta(days=REVIEW_CYCLE_DAYS)
    item.save(
        update_fields=[
            "status", "current_version", "last_reviewed_at",
            "next_review_due_at", "updated_at",
        ]
    )
    record("disclosure.published", tenant=item.tenant, actor=user, obj=item, request=request)

    # Disclosure content is public by definition; expose attached files and
    # move local paths from tenant/private to tenant/public for local testing.
    from apps.documents.models import FileAsset
    from apps.documents.services import change_asset_visibility

    for asset in FileAsset.objects.filter(disclosure_documents__version=version):
        change_asset_visibility(asset, FileAsset.Visibility.PUBLIC)

    # Local import avoids a circular dependency between apps.
    from apps.search.services import index_disclosure_item

    index_disclosure_item(item)
    return item


def attach_document(item, user, file_asset_id, label="", is_primary=False, request=None):
    """Attach an uploaded file to the item's working draft version."""
    from apps.documents.models import FileAsset

    from .models import TenantDisclosureDocument

    if not file_asset_id:
        raise ValidationError({"file_asset_id": "file_asset_id is required."})
    asset = FileAsset.objects.filter(pk=file_asset_id, tenant=item.tenant).first()
    if asset is None:
        raise ValidationError("File not found for this institution.")

    version = item.versions.filter(status=VersionStatus.DRAFT).first()
    if version is None:
        version = upsert_draft(item, user, {}, request=request)

    document = TenantDisclosureDocument.objects.create(
        tenant=item.tenant,
        version=version,
        file_asset=asset,
        document_label=label,
        is_primary=is_primary,
    )
    record("disclosure.document_attached", tenant=item.tenant, actor=user, obj=item, request=request)
    return document


def mark_not_applicable(item, user, reason, request=None):
    if not item.definition.allow_not_applicable:
        raise ValidationError("This UGC item cannot be marked Not Applicable.")
    if item.status in (ItemStatus.UNDER_REVIEW, ItemStatus.APPROVED):
        raise ValidationError("Complete or reject the active review before marking this item Not Applicable.")
    if not reason or not reason.strip():
        raise ValidationError("A reason is required to mark an item Not Applicable.")

    item.versions.filter(status__in=[VersionStatus.DRAFT, VersionStatus.SUBMITTED, VersionStatus.APPROVED]).update(
        status=VersionStatus.ARCHIVED
    )
    now = timezone.now()
    item.applicability_status = TenantDisclosureItem.Applicability.NOT_APPLICABLE
    item.status = ItemStatus.NOT_APPLICABLE
    item.not_applicable_reason = reason.strip()
    item.last_reviewed_at = now
    item.next_review_due_at = now + timedelta(days=REVIEW_CYCLE_DAYS)
    item.save(
        update_fields=[
            "applicability_status", "status", "not_applicable_reason",
            "last_reviewed_at", "next_review_due_at", "updated_at",
        ]
    )
    record("disclosure.marked_not_applicable", tenant=item.tenant, actor=user, obj=item, request=request)
    return item


def reopen_applicable(item, user, request=None):
    if item.applicability_status != TenantDisclosureItem.Applicability.NOT_APPLICABLE:
        raise ValidationError("This item is already applicable.")

    item.applicability_status = TenantDisclosureItem.Applicability.APPLICABLE
    item.not_applicable_reason = ""
    item.next_review_due_at = None
    if item.current_version and item.current_version.status == VersionStatus.PUBLISHED:
        item.status = ItemStatus.PUBLISHED
    elif item.versions.filter(status=VersionStatus.DRAFT).exists():
        item.status = ItemStatus.DRAFT
    else:
        item.status = ItemStatus.NOT_STARTED
    item.save(
        update_fields=[
            "applicability_status", "not_applicable_reason", "next_review_due_at",
            "status", "updated_at",
        ]
    )
    record("disclosure.reopened_applicable", tenant=item.tenant, actor=user, obj=item, request=request)
    return item




def disclosure_revision_timeline(item):
    """Return authenticated revision and evidence timeline for one tenant disclosure item.

    The payload is tenant-scoped by the caller-provided item. It intentionally
    exposes document metadata for private/restricted evidence to authorized
    admins, but never includes private storage paths or URLs. Public URLs are
    included only when FileAsset visibility is public.
    """
    versions = list(
        item.versions.select_related("submitted_by", "approved_by", "published_by")
        .prefetch_related("documents__file_asset")
        .order_by("-version_number")
    )

    version_rows = []
    evidence_rows = []
    visibility_counts = {"public": 0, "tenant_private": 0, "restricted": 0}
    lifecycle_counts = _empty_evidence_lifecycle_counts()
    replacement_recommended_count = 0
    current_version_id = str(item.current_version_id) if item.current_version_id else None

    for version in versions:
        documents = list(version.documents.all())
        document_summary = _document_visibility_summary(documents)
        version_rows.append(
            {
                "id": str(version.id),
                "version_number": version.version_number,
                "is_current": str(version.id) == current_version_id,
                "status": version.status,
                "title": version.title,
                "change_summary": version.change_summary,
                "submitted_at": version.submitted_at,
                "submitted_by": _user_payload(version.submitted_by),
                "approved_at": version.approved_at,
                "approved_by": _user_payload(version.approved_by),
                "published_at": version.published_at,
                "published_by": _user_payload(version.published_by),
                "created_at": version.created_at,
                "updated_at": version.updated_at,
                "documents_count": len(documents),
                "document_visibility_summary": document_summary,
            }
        )
        for document in documents:
            row = _evidence_document_row(document, version)
            visibility = row["file_asset"]["visibility"]
            if visibility in visibility_counts:
                visibility_counts[visibility] += 1
            status = row["lifecycle"]["status"]
            if status in lifecycle_counts:
                lifecycle_counts[status] += 1
            if row["lifecycle"]["replacement_recommended"]:
                replacement_recommended_count += 1
            evidence_rows.append(row)

    evidence_rows.sort(
        key=lambda row: (row["version_number"], row["attached_at"] or row["created_at"]),
        reverse=True,
    )

    return {
        "tenant": {"id": str(item.tenant_id), "slug": item.tenant.slug, "name": item.tenant.name},
        "item": _timeline_item_row(item),
        "summary": {
            "versions_count": len(version_rows),
            "evidence_documents_count": len(evidence_rows),
            "public_documents_count": visibility_counts["public"],
            "tenant_private_documents_count": visibility_counts["tenant_private"],
            "restricted_documents_count": visibility_counts["restricted"],
            "has_current_public_version": bool(
                item.current_version_id and item.current_version.status == VersionStatus.PUBLISHED
            ),
            "evidence_lifecycle_counts": lifecycle_counts,
            "replacement_recommended_documents_count": replacement_recommended_count,
        },
        "policy": evidence_lifecycle_policy(),
        "versions": version_rows,
        "evidence_timeline": evidence_rows,
    }


def _timeline_item_row(item):
    definition = item.definition
    section = definition.section
    return {
        "id": str(item.id),
        "code": definition.code,
        "title": definition.title,
        "section": section.code,
        "section_name": section.name,
        "framework_code": section.framework.code if section.framework_id else None,
        "status": item.status,
        "applicability_status": item.applicability_status,
        "current_version_id": str(item.current_version_id) if item.current_version_id else None,
        "current_version_number": item.current_version.version_number if item.current_version_id else None,
        "last_reviewed_at": item.last_reviewed_at,
        "next_review_due_at": item.next_review_due_at,
        **disclosure_assignment_payload(item),
    }


def _document_visibility_summary(documents):
    summary = {"total": 0, "public": 0, "tenant_private": 0, "restricted": 0}
    for document in documents:
        visibility = document.file_asset.visibility
        summary["total"] += 1
        if visibility in summary:
            summary[visibility] += 1
    return summary


def _evidence_document_row(document, version):
    asset = document.file_asset
    is_public = asset.visibility == asset.Visibility.PUBLIC
    return {
        "id": str(document.id),
        "version_id": str(version.id),
        "version_number": version.version_number,
        "version_status": version.status,
        "document_label": document.document_label or asset.original_filename,
        "is_primary": document.is_primary,
        "attached_at": document.created_at,
        "created_at": document.created_at,
        "updated_at": document.updated_at,
        "lifecycle": evidence_document_lifecycle(document),
        "file_asset": {
            "id": str(asset.id),
            "filename": asset.original_filename,
            "mime_type": asset.mime_type,
            "size_bytes": asset.size_bytes,
            "visibility": asset.visibility,
            "is_public": is_public,
            "public_url": asset.public_url if is_public else None,
            "category_id": str(asset.category_id) if asset.category_id else None,
        },
    }


def evidence_lifecycle_policy():
    return {
        "review_due_soon_days": EVIDENCE_REVIEW_DUE_SOON_DAYS,
        "expiry_due_soon_days": EVIDENCE_EXPIRY_DUE_SOON_DAYS,
        "scope": "disclosure_evidence_mapping",
        "notes": [
            "Evidence freshness is stored on TenantDisclosureDocument so file assets can still be reused safely elsewhere.",
            "Private and restricted evidence metadata is visible only to authorized tenant admins; public APIs still expose public files only.",
            "This policy classifies evidence freshness and replacement need; broader storage lifecycle remains a P7 responsibility.",
        ],
    }


def evidence_document_lifecycle(document, *, now=None):
    now = now or timezone.now()
    review_due_soon_cutoff = now + timedelta(days=EVIDENCE_REVIEW_DUE_SOON_DAYS)
    expiry_due_soon_cutoff = now + timedelta(days=EVIDENCE_EXPIRY_DUE_SOON_DAYS)
    reasons = []
    severity = "ok"
    status = "current"
    replacement_recommended = False

    if document.replacement_status in {
        TenantDisclosureDocument.ReplacementStatus.SUPERSEDED,
        TenantDisclosureDocument.ReplacementStatus.ARCHIVED,
    }:
        status = document.replacement_status
        severity = "neutral"
        replacement_recommended = False
        reasons.append(f"Evidence is marked {document.replacement_status.replace('_', ' ')}.")
    elif document.evidence_expires_at and document.evidence_expires_at < now:
        status = "expired"
        severity = "critical"
        replacement_recommended = True
        reasons.append("Evidence expiry date has passed.")
    elif document.replacement_status == TenantDisclosureDocument.ReplacementStatus.REPLACEMENT_RECOMMENDED:
        status = "replacement_recommended"
        severity = "warning"
        replacement_recommended = True
        reasons.append("Evidence is manually marked for replacement.")
    elif document.evidence_review_due_at and document.evidence_review_due_at < now:
        status = "review_overdue"
        severity = "warning"
        replacement_recommended = True
        reasons.append("Evidence review date is overdue.")
    elif document.evidence_expires_at and document.evidence_expires_at <= expiry_due_soon_cutoff:
        status = "expiring_soon"
        severity = "warning"
        reasons.append("Evidence expiry date is approaching.")
    elif document.evidence_review_due_at and document.evidence_review_due_at <= review_due_soon_cutoff:
        status = "review_due_soon"
        severity = "warning"
        reasons.append("Evidence review date is approaching.")
    elif not document.evidence_review_due_at and not document.evidence_expires_at:
        status = "unknown"
        severity = "warning"
        reasons.append("No evidence review or expiry date has been recorded.")

    return {
        "status": status,
        "severity": severity,
        "replacement_status": document.replacement_status,
        "replacement_recommended": replacement_recommended,
        "evidence_review_due_at": document.evidence_review_due_at,
        "evidence_expires_at": document.evidence_expires_at,
        "replaced_by_document_id": str(document.replaced_by_id) if document.replaced_by_id else None,
        "lifecycle_notes": document.lifecycle_notes,
        "lifecycle_updated_at": document.lifecycle_updated_at,
        "lifecycle_updated_by": _user_payload(document.lifecycle_updated_by),
        "reasons": reasons,
    }


def _empty_evidence_lifecycle_counts():
    return {
        "current": 0,
        "unknown": 0,
        "review_due_soon": 0,
        "review_overdue": 0,
        "expiring_soon": 0,
        "expired": 0,
        "replacement_recommended": 0,
        "superseded": 0,
        "archived": 0,
    }


def evidence_summary_for_tenant(tenant, *, limit=25):
    documents = list(
        TenantDisclosureDocument.objects.for_tenant(tenant)
        .select_related(
            "version",
            "version__item",
            "version__item__definition__section",
            "file_asset",
            "lifecycle_updated_by",
            "replaced_by",
        )
        .order_by("version__item__definition__section__sequence", "version__item__definition__sequence", "created_at")
    )
    counts = _empty_evidence_lifecycle_counts()
    action_required = []
    visibility_counts = {"public": 0, "tenant_private": 0, "restricted": 0}
    for document in documents:
        lifecycle = evidence_document_lifecycle(document)
        if lifecycle["status"] in counts:
            counts[lifecycle["status"]] += 1
        visibility = document.file_asset.visibility
        if visibility in visibility_counts:
            visibility_counts[visibility] += 1
        if lifecycle["severity"] in {"warning", "critical"} and lifecycle["status"] not in {"superseded", "archived"}:
            action_required.append(_evidence_action_row(document, lifecycle))
    return {
        "policy": evidence_lifecycle_policy(),
        "summary": {
            "total_documents": len(documents),
            "action_required_documents": len(action_required),
            "critical_documents": sum(1 for row in action_required if row["severity"] == "critical"),
            "replacement_recommended_documents": sum(1 for row in action_required if row["replacement_recommended"]),
            "lifecycle_counts": counts,
            "visibility_counts": visibility_counts,
        },
        "action_required": action_required[:limit],
    }


def _evidence_action_row(document, lifecycle):
    item = document.version.item
    return {
        "id": str(document.id),
        "item_id": str(item.id),
        "item_code": item.definition.code,
        "item_title": item.definition.title,
        "section": item.definition.section.code,
        "version_id": str(document.version_id),
        "version_number": document.version.version_number,
        "document_label": document.document_label or document.file_asset.original_filename,
        "filename": document.file_asset.original_filename,
        "visibility": document.file_asset.visibility,
        "status": lifecycle["status"],
        "severity": lifecycle["severity"],
        "replacement_recommended": lifecycle["replacement_recommended"],
        "evidence_review_due_at": lifecycle["evidence_review_due_at"],
        "evidence_expires_at": lifecycle["evidence_expires_at"],
        "reasons": lifecycle["reasons"],
    }


def update_evidence_lifecycle(item, document_id, actor, data, request=None):
    document = _tenant_item_document(item, document_id)
    before = _evidence_document_row(document, document.version)["lifecycle"]
    changed_fields = []

    scalar_fields = ["evidence_review_due_at", "evidence_expires_at", "replacement_status", "lifecycle_notes"]
    for field in scalar_fields:
        if field in data:
            value = data[field]
            if field == "lifecycle_notes":
                value = (value or "").strip()
            setattr(document, field, value)
            changed_fields.append(field)

    if "replaced_by_document_id" in data:
        replacement_id = data["replaced_by_document_id"]
        replacement = _tenant_item_document(item, replacement_id) if replacement_id else None
        if replacement and replacement.id == document.id:
            raise ValidationError({"replaced_by_document_id": "Evidence cannot replace itself."})
        document.replaced_by = replacement
        changed_fields.append("replaced_by")

    if not changed_fields:
        return document

    now = timezone.now()
    document.lifecycle_updated_by = actor if getattr(actor, "is_authenticated", False) else None
    document.lifecycle_updated_at = now
    document.save(update_fields=[*changed_fields, "lifecycle_updated_by", "lifecycle_updated_at", "updated_at"])
    document = _tenant_item_document(item, document.id)
    record(
        "disclosure.evidence_lifecycle_updated",
        tenant=item.tenant,
        actor=actor,
        obj=item,
        before=before,
        after=_evidence_document_row(document, document.version)["lifecycle"],
        request=request,
    )
    return document


def _tenant_item_document(item, document_id):
    if not document_id:
        raise ValidationError({"document_id": "Document id is required."})
    document = (
        TenantDisclosureDocument.objects.for_tenant(item.tenant)
        .select_related(
            "version",
            "version__item",
            "version__item__definition__section",
            "file_asset",
            "lifecycle_updated_by",
            "replaced_by",
        )
        .filter(pk=document_id, version__item=item)
        .first()
    )
    if document is None:
        raise ValidationError("Evidence document not found for this disclosure item.")
    return document


def _user_payload(user):
    if user is None:
        return None
    return {
        "id": str(user.id),
        "label": user.full_name or user.email,
        "email": user.email,
    }

def missing_content_requirements(version):
    """Return human-readable missing requirements for the version's expected public content type."""
    expected = version.item.definition.expected_content_type
    has_body = bool((version.content_body or "").strip())
    has_structured_data = bool(version.structured_data)
    has_external_links = bool(version.external_links)
    has_documents = version.documents.exists() if version.pk else False

    if expected == DisclosureItemDefinition.ContentType.RICH_TEXT and not has_body:
        return ["Content body is required for this rich-text disclosure item."]
    if expected == DisclosureItemDefinition.ContentType.DOCUMENT and not has_documents:
        return ["At least one attached document is required for this document disclosure item."]
    if expected == DisclosureItemDefinition.ContentType.LINK and not has_external_links:
        return ["At least one external link is required for this link disclosure item."]
    if expected in (
        DisclosureItemDefinition.ContentType.STRUCTURED_RECORD,
        DisclosureItemDefinition.ContentType.CONTACT,
    ) and not (has_structured_data or has_body):
        return ["Structured data or explanatory content is required for this disclosure item."]
    if expected == DisclosureItemDefinition.ContentType.GALLERY and not (
        has_documents or has_external_links or has_structured_data or has_body
    ):
        return ["Gallery disclosure requires image/document references, external links, structured data, or explanatory content."]
    if expected == DisclosureItemDefinition.ContentType.MIXED and not (
        has_body or has_structured_data or has_external_links or has_documents
    ):
        return ["Add content, structured data, links, or documents before submitting this disclosure item."]
    return []


def workflow_queue(tenant):
    """Return actionable disclosure workflow buckets for the tenant dashboard."""
    now = timezone.now()
    due_soon_cutoff = now + timedelta(days=30)
    items = list(
        TenantDisclosureItem.objects.for_tenant(tenant)
        .select_related("definition__section", "current_version", "assigned_owner_membership__user", "assigned_reviewer_membership__user", "assignment_updated_by")
        .prefetch_related("versions")
        .order_by("definition__section__sequence", "definition__sequence")
    )
    buckets = {
        "drafts": [],
        "submitted_for_review": [],
        "changes_requested": [],
        "approved_for_publish": [],
        "published_with_pending_revision": [],
        "not_applicable": [],
        "review_overdue": [],
        "review_due_soon": [],
    }

    for item in items:
        row = _workflow_queue_row(item)
        draft_exists = any(version.status == VersionStatus.DRAFT for version in item.versions.all())
        submitted_exists = any(version.status == VersionStatus.SUBMITTED for version in item.versions.all())
        approved_exists = any(version.status == VersionStatus.APPROVED for version in item.versions.all())

        if item.status == ItemStatus.DRAFT or draft_exists:
            buckets["drafts"].append(row)
        if item.status == ItemStatus.UNDER_REVIEW or submitted_exists:
            buckets["submitted_for_review"].append(row)
        if item.status == ItemStatus.CHANGES_REQUESTED:
            buckets["changes_requested"].append(row)
        if item.status == ItemStatus.APPROVED or approved_exists:
            buckets["approved_for_publish"].append(row)
        if item.current_version_id and (draft_exists or submitted_exists or approved_exists):
            buckets["published_with_pending_revision"].append(row)
        if item.status == ItemStatus.NOT_APPLICABLE:
            buckets["not_applicable"].append(row)

        if item.next_review_due_at:
            if item.next_review_due_at < now:
                buckets["review_overdue"].append(row)
            elif item.next_review_due_at <= due_soon_cutoff:
                buckets["review_due_soon"].append(row)

    return {
        "summary": {key: len(value) for key, value in buckets.items()},
        "queues": buckets,
        "generated_at": now,
    }


def _workflow_queue_row(item):
    current = item.current_version
    versions = list(item.versions.all())
    latest = versions[0] if versions else None
    draft = next((version for version in versions if version.status == VersionStatus.DRAFT), None)
    submitted = next((version for version in versions if version.status == VersionStatus.SUBMITTED), None)
    approved = next((version for version in versions if version.status == VersionStatus.APPROVED), None)
    return {
        "id": str(item.id),
        "code": item.definition.code,
        "title": item.definition.title,
        "section": item.definition.section.code,
        "section_name": item.definition.section.name,
        "status": item.status,
        "applicability_status": item.applicability_status,
        "allow_not_applicable": item.definition.allow_not_applicable,
        "current_public_version_number": current.version_number if current else None,
        "latest_version_number": latest.version_number if latest else None,
        "draft_version_number": draft.version_number if draft else None,
        "submitted_version_number": submitted.version_number if submitted else None,
        "approved_version_number": approved.version_number if approved else None,
        "last_reviewed_at": item.last_reviewed_at,
        "next_review_due_at": item.next_review_due_at,
        **disclosure_assignment_payload(item),
        "updated_at": item.updated_at,
    }

def compliance_report(tenant):
    """Compliance % = (Published + Approved Not Applicable) / Total x 100 (plan 19.4)."""
    items = TenantDisclosureItem.objects.for_tenant(tenant).select_related("definition__section")
    total = items.count()

    status_counts = {status: 0 for status, _ in ItemStatus.choices}
    sections = {}
    for item in items:
        status_counts[item.status] += 1
        section = item.definition.section
        bucket = sections.setdefault(
            section.code,
            {"code": section.code, "name": section.name, "total": 0, "compliant": 0},
        )
        bucket["total"] += 1
        if item.status in COMPLIANT_ITEM_STATUSES:
            bucket["compliant"] += 1

    compliant = status_counts[ItemStatus.PUBLISHED] + status_counts[ItemStatus.NOT_APPLICABLE]
    return {
        "total_items": total,
        "status_counts": status_counts,
        "compliance_percentage": _percentage(compliant, total),
        "sections": [
            {
                **bucket,
                "compliance_percentage": _percentage(bucket["compliant"], bucket["total"]),
            }
            for bucket in sections.values()
        ],
    }


def compliance_review(tenant):
    """Return a richer compliance review for the tenant admin dashboard.

    This report intentionally does not change any database state. It checks
    three things that matter before local pilot testing:
    1. the global UGC catalog seeded in the database still matches the code catalog;
    2. this tenant has a checklist row for every UGC item definition; and
    3. which mandatory public-disclosure items still need action.
    """
    now = timezone.now()
    due_soon_cutoff = now + timedelta(days=30)

    items = list(
        TenantDisclosureItem.objects.for_tenant(tenant)
        .select_related("definition__section", "current_version", "assigned_owner_membership__user", "assigned_reviewer_membership__user", "assignment_updated_by")
        .order_by("definition__section__sequence", "definition__sequence")
    )
    total = len(items)
    status_counts = {status: 0 for status, _ in ItemStatus.choices}
    sections = {}
    queues = {status: [] for status in WORKFLOW_QUEUE_STATUSES}
    critical_missing = []
    due_soon_items = []
    overdue_items = []

    for item in items:
        status_counts[item.status] += 1
        definition = item.definition
        section = definition.section
        version = item.current_version
        compliant = item.status in COMPLIANT_ITEM_STATUSES
        overdue = bool(item.next_review_due_at and item.next_review_due_at < now)
        due_soon = bool(
            item.next_review_due_at and now <= item.next_review_due_at <= due_soon_cutoff
        )
        row = _item_review_row(item, overdue=overdue, due_soon=due_soon)

        bucket = sections.setdefault(
            section.code,
            {
                "code": section.code,
                "name": section.name,
                "sequence": section.sequence,
                "total": 0,
                "compliant": 0,
                "attention_required": 0,
                "mandatory_total": 0,
                "mandatory_compliant": 0,
                "status_counts": {status: 0 for status, _ in ItemStatus.choices},
                "last_published_at": None,
            },
        )
        bucket["total"] += 1
        bucket["status_counts"][item.status] += 1
        if definition.is_mandatory:
            bucket["mandatory_total"] += 1
        if compliant:
            bucket["compliant"] += 1
            if definition.is_mandatory:
                bucket["mandatory_compliant"] += 1
        else:
            bucket["attention_required"] += 1
            if definition.is_mandatory:
                critical_missing.append(row)

        if item.status in queues:
            queues[item.status].append(row)
        if overdue:
            overdue_items.append(row)
        elif due_soon:
            due_soon_items.append(row)

        if version and version.published_at:
            current_last = bucket["last_published_at"]
            if current_last is None or version.published_at > current_last:
                bucket["last_published_at"] = version.published_at

    compliant_count = status_counts[ItemStatus.PUBLISHED] + status_counts[ItemStatus.NOT_APPLICABLE]
    approved_not_published = status_counts[ItemStatus.APPROVED]
    under_review = status_counts[ItemStatus.UNDER_REVIEW]
    blocked_count = (
        status_counts[ItemStatus.NOT_STARTED]
        + status_counts[ItemStatus.DRAFT]
        + status_counts[ItemStatus.CHANGES_REQUESTED]
        + status_counts[ItemStatus.EXPIRED]
    )
    assigned_owner_count = sum(1 for item in items if item.assigned_owner_membership_id)
    assigned_reviewer_count = sum(1 for item in items if item.assigned_reviewer_membership_id)
    unassigned_mandatory_count = sum(
        1
        for item in items
        if item.definition.is_mandatory and not item.assigned_owner_membership_id
    )

    section_rows = []
    for bucket in sorted(sections.values(), key=lambda value: value["sequence"]):
        bucket["compliance_percentage"] = _percentage(bucket["compliant"], bucket["total"])
        bucket["mandatory_compliance_percentage"] = _percentage(
            bucket["mandatory_compliant"], bucket["mandatory_total"]
        )
        section_rows.append(bucket)

    coverage = catalog_coverage(tenant)
    recommended_actions = _recommended_actions(
        coverage=coverage,
        critical_missing_count=len(critical_missing),
        under_review=under_review,
        approved_not_published=approved_not_published,
        overdue_count=len(overdue_items),
    )

    return {
        "tenant": {
            "id": str(tenant.id),
            "slug": tenant.slug,
            "name": tenant.name,
            "institution_type": tenant.institution_type,
        },
        "summary": {
            "total_items": total,
            "compliant_items": compliant_count,
            "non_compliant_items": max(total - compliant_count, 0),
            "critical_missing_items": len(critical_missing),
            "under_review_items": under_review,
            "approved_not_published_items": approved_not_published,
            "blocked_items": blocked_count,
            "overdue_review_items": len(overdue_items),
            "due_soon_review_items": len(due_soon_items),
            "assigned_owner_items": assigned_owner_count,
            "assigned_reviewer_items": assigned_reviewer_count,
            "unassigned_mandatory_items": unassigned_mandatory_count,
            "compliance_percentage": _percentage(compliant_count, total),
            "generated_at": now,
        },
        "status_counts": status_counts,
        "sections": section_rows,
        "workflow_queues": {
            status: {"count": len(rows), "items": rows[:10]}
            for status, rows in queues.items()
        },
        "critical_missing": critical_missing[:50],
        "review_calendar": {
            "overdue": overdue_items[:25],
            "due_soon": due_soon_items[:25],
        },
        "catalog_coverage": coverage,
        "recommended_actions": recommended_actions,
    }


def catalog_coverage(tenant):
    expected_section_codes = [code for code, _name, _sequence in DISCLOSURE_SECTIONS]
    expected_item_codes = [code for code, *_rest in DISCLOSURE_ITEMS]
    db_section_codes = set(
        DisclosureSection.objects.filter(
            framework__code=DEFAULT_DISCLOSURE_FRAMEWORK_CODE
        ).values_list("code", flat=True)
    )
    db_item_codes = set(
        DisclosureItemDefinition.objects.filter(
            section__framework__code=DEFAULT_DISCLOSURE_FRAMEWORK_CODE
        ).values_list("code", flat=True)
    )
    tenant_item_codes = set(
        TenantDisclosureItem.objects.for_tenant(tenant).values_list("definition__code", flat=True)
    )

    missing_section_codes = [code for code in expected_section_codes if code not in db_section_codes]
    extra_section_codes = sorted(code for code in db_section_codes if code not in expected_section_codes)
    missing_item_definition_codes = [code for code in expected_item_codes if code not in db_item_codes]
    extra_item_definition_codes = sorted(code for code in db_item_codes if code not in expected_item_codes)
    tenant_missing_item_codes = [code for code in expected_item_codes if code not in tenant_item_codes]
    tenant_extra_item_codes = sorted(code for code in tenant_item_codes if code not in expected_item_codes)

    return {
        "expected_sections_count": len(expected_section_codes),
        "seeded_sections_count": len(db_section_codes),
        "expected_items_count": len(expected_item_codes),
        "seeded_item_definitions_count": len(db_item_codes),
        "tenant_checklist_items_count": len(tenant_item_codes),
        "missing_section_codes": missing_section_codes,
        "extra_section_codes": extra_section_codes,
        "missing_item_definition_codes": missing_item_definition_codes,
        "extra_item_definition_codes": extra_item_definition_codes,
        "tenant_missing_item_codes": tenant_missing_item_codes,
        "tenant_extra_item_codes": tenant_extra_item_codes,
        "is_catalog_complete": not missing_section_codes and not missing_item_definition_codes,
        "is_tenant_checklist_complete": not tenant_missing_item_codes,
    }


def _item_review_row(item, *, overdue=False, due_soon=False):
    definition = item.definition
    version = item.current_version
    return {
        "id": str(item.id),
        "code": definition.code,
        "title": definition.title,
        "section": definition.section.code,
        "section_name": definition.section.name,
        "status": item.status,
        "applicability_status": item.applicability_status,
        "allow_not_applicable": definition.allow_not_applicable,
        "expected_content_type": definition.expected_content_type,
        "is_mandatory": definition.is_mandatory,
        "last_reviewed_at": item.last_reviewed_at,
        "next_review_due_at": item.next_review_due_at,
        "is_review_overdue": overdue,
        "is_review_due_soon": due_soon,
        "published_at": version.published_at if version else None,
        **disclosure_assignment_payload(item),
    }


def compliance_dashboard(tenant):
    """Frontend-friendly compliance dashboard payload.

    This is intentionally read-only. It combines compliance status, workflow
    queues, checklist reconciliation status, and next actions without calling
    ensure_checklist or any other seeding helper.
    """
    review = compliance_review(tenant)
    queue = workflow_queue(tenant)
    reconciliation = checklist_reconciliation_plan(tenant)
    reminders = compliance_reminder_report(tenant)
    evidence = evidence_summary_for_tenant(tenant)
    summary = review["summary"]
    coverage = review["catalog_coverage"]

    cards = [
        {
            "key": "compliance_percentage",
            "label": "Compliance readiness",
            "value": summary["compliance_percentage"],
            "unit": "%",
            "severity": _severity_for_percentage(summary["compliance_percentage"]),
        },
        {
            "key": "critical_missing_items",
            "label": "Mandatory items needing action",
            "value": summary["critical_missing_items"],
            "unit": "items",
            "severity": "critical" if summary["critical_missing_items"] else "ok",
        },
        {
            "key": "approved_not_published_items",
            "label": "Approved but not public",
            "value": summary["approved_not_published_items"],
            "unit": "items",
            "severity": "warning" if summary["approved_not_published_items"] else "ok",
        },
        {
            "key": "review_overdue_items",
            "label": "Overdue review",
            "value": summary["overdue_review_items"],
            "unit": "items",
            "severity": "critical" if summary["overdue_review_items"] else "ok",
        },
        {
            "key": "checklist_missing_items",
            "label": "Missing checklist rows",
            "value": reconciliation["missing_items_count"],
            "unit": "items",
            "severity": "critical" if reconciliation["missing_items_count"] else "ok",
        },
        {
            "key": "unassigned_mandatory_items",
            "label": "Mandatory items without owner",
            "value": summary["unassigned_mandatory_items"],
            "unit": "items",
            "severity": "warning" if summary["unassigned_mandatory_items"] else "ok",
        },
        {
            "key": "reminder_escalations",
            "label": "Reminder escalations",
            "value": reminders["summary"]["total_escalations"],
            "unit": "items",
            "severity": "critical" if reminders["summary"]["critical_escalations"] else ("warning" if reminders["summary"]["total_escalations"] else "ok"),
        },
        {
            "key": "evidence_action_required",
            "label": "Evidence needing review/replacement",
            "value": evidence["summary"]["action_required_documents"],
            "unit": "documents",
            "severity": "critical" if evidence["summary"]["critical_documents"] else ("warning" if evidence["summary"]["action_required_documents"] else "ok"),
        },
    ]

    unassigned_mandatory = [
        item
        for item in review["critical_missing"]
        if item.get("is_mandatory") and item.get("assigned_owner") is None
    ]

    return {
        "tenant": review["tenant"],
        "generated_at": summary["generated_at"],
        "summary": summary,
        "cards": cards,
        "status_counts": review["status_counts"],
        "sections": review["sections"],
        "workflow": {
            "summary": queue["summary"],
            "queues": queue["queues"],
            "generated_at": queue["generated_at"],
        },
        "reconciliation": {
            "is_catalog_complete": coverage["is_catalog_complete"],
            "is_tenant_checklist_complete": coverage["is_tenant_checklist_complete"],
            "missing_section_codes": coverage["missing_section_codes"],
            "missing_item_definition_codes": coverage["missing_item_definition_codes"],
            "tenant_missing_item_codes": coverage["tenant_missing_item_codes"],
            "tenant_extra_item_codes": coverage["tenant_extra_item_codes"],
            "missing_items": reconciliation["missing_items"],
            "missing_items_count": reconciliation["missing_items_count"],
            "can_reconcile": reconciliation["can_reconcile"],
            "reconcile_endpoint": "/api/v1/disclosures/checklist/reconcile/",
        },
        "reminders": {
            "summary": reminders["summary"],
            "policy": reminders["policy"],
            "buckets": reminders["buckets"],
            "escalations": reminders["escalations"],
            "admin_escalation_recipients": reminders["admin_escalation_recipients"],
            "email_delivery_enabled": reminders["email_delivery_enabled"],
            "transport": reminders["transport"],
            "endpoint": "/api/v1/disclosures/reminders/",
        },
        "evidence": evidence,
        "attention": {
            "critical_missing": review["critical_missing"],
            "unassigned_mandatory": unassigned_mandatory[:25],
            "review_calendar": review["review_calendar"],
            "recommended_actions": review["recommended_actions"],
        },
    }


def _severity_for_percentage(percentage):
    if percentage >= 90:
        return "ok"
    if percentage >= 60:
        return "warning"
    return "critical"


def _recommended_actions(
    *, coverage, critical_missing_count, under_review, approved_not_published, overdue_count
):
    actions = []
    if not coverage["is_catalog_complete"]:
        actions.append(
            "Run seed_platform and review the UGC catalog because one or more expected disclosure definitions are missing."
        )
    if not coverage["is_tenant_checklist_complete"]:
        actions.append(
            "Run ensure_checklist for this tenant because one or more UGC checklist rows are missing."
        )
    if critical_missing_count:
        actions.append(
            "Start with critical missing UGC items. Publish applicable items or mark allowed items Not Applicable with a reason."
        )
    if under_review:
        actions.append("Review submitted disclosure items and either approve them or request changes.")
    if approved_not_published:
        actions.append("Publish approved disclosure items so they become visible on the public website.")
    if overdue_count:
        actions.append("Review overdue published or Not Applicable items before the public disclosure becomes stale.")
    if not actions:
        actions.append("No immediate compliance blocker found. Continue periodic review and document freshness checks.")
    return actions


def _percentage(numerator, denominator):
    return round((numerator / denominator) * 100, 2) if denominator else 0.0
