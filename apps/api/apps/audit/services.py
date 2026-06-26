"""Helper for writing and classifying audit log entries."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.forms.models import model_to_dict


ACTION_CATEGORY_CATALOG: dict[str, dict[str, Any]] = {
    "website": {
        "label": "Website builder",
        "description": "Pages, homepage, branding, navigation, footer, launch centre, presets and website readiness actions.",
        "prefixes": ["website."],
    },
    "media": {
        "label": "Media library",
        "description": "Logo, images, PDFs and academic website files managed through the media manager.",
        "prefixes": ["media.", "document."],
    },
    "users": {
        "label": "Users and sub-admins",
        "description": "Tenant users, memberships, sub-admin access profiles and page/module assignments.",
        "prefixes": ["user.", "subadmin.", "auth."],
    },
    "roles": {
        "label": "Roles and permissions",
        "description": "Tenant roles, RBAC permissions and managed access roles.",
        "prefixes": ["role.", "rbac."],
    },
    "disclosures": {
        "label": "Compliance disclosures",
        "description": "UGC disclosure workflow, approval, publication and document attachment actions.",
        "prefixes": ["disclosure.", "disclosures."],
    },
    "tenant": {
        "label": "Institution settings",
        "description": "Tenant identity, public settings, domain, theme and module enablement changes.",
        "prefixes": ["tenant.", "module."],
    },
    "search": {
        "label": "Search and indexing",
        "description": "Public search re-indexing and searchable public content updates.",
        "prefixes": ["search."],
    },
    "payments": {
        "label": "Payments",
        "description": "Payment order, gateway simulation and reconciliation-related changes.",
        "prefixes": ["payment."],
    },
    "billing": {
        "label": "Billing and subscriptions",
        "description": "SaaS plan assignment, subscription invoices, billing notes and plan-limit override changes.",
        "prefixes": ["billing."],
    },
    "support": {
        "label": "Support operations",
        "description": "Platform support notes, support access grants, incident handover and support-led tenant operations.",
        "prefixes": ["support."],
    },
    "observability": {
        "label": "Observability",
        "description": "Tenant health, error lifecycle, alert lifecycle, analytics and operational incident actions.",
        "prefixes": ["observability."],
    },
    "security": {
        "label": "Security",
        "description": "Security-control reviews, headers, incidents, privacy requests and privacy purpose inventory actions.",
        "prefixes": ["security.", "privacy."],
    },
    "system": {
        "label": "System / other",
        "description": "System-generated and uncategorised activity.",
        "prefixes": [],
    },
}

RISK_LEVEL_CATALOG = [
    {"key": "critical", "label": "Critical", "description": "Public launch, publish, permission, user-access or destructive actions."},
    {"key": "high", "label": "High", "description": "Major website configuration, role, compliance approval or public visibility changes."},
    {"key": "medium", "label": "Medium", "description": "Normal content, media, navigation and workflow updates."},
    {"key": "low", "label": "Low", "description": "Readiness, seed, generated helper or low-risk operational activity."},
]

CRITICAL_KEYWORDS = (
    "open_public_site",
    "publish",
    "published",
    "access_",
    "permission",
    "role.",
    "membership_removed",
    "removed",
    "deleted",
    "archived",
    "suspend",
    "maintenance",
    "indexing",
    "mark_tenant_active",
    "tenant.onboarding_activate",
    "support.access_grant",
    "observability.error.resolved",
    "observability.alert.resolved",
    "observability.alert.created",
    "billing.subscription.assigned",
    "billing.limit_override",
    "security.incident",
    "security.dependency_scan.completed",
    "privacy.data_subject_request",
)
HIGH_KEYWORDS = (
    "branding",
    "launch",
    "theme",
    "config",
    "setup_wizard",
    "onboarding_starter_setup",
    "onboarding_mark_ready",
    "onboarding_block",
    "activation_request",
    "features_generated",
    "approve",
    "approved",
    "request_changes",
    "membership_created",
    "membership_updated",
    "module.updated",
    "support.note",
    "observability.alert.acknowledged",
    "observability.error.ignored",
    "billing.invoice",
    "billing.plan",
    "security.control",
    "security.csp_report.updated",
    "security.dependency_scan",
    "privacy.purpose",
)
LOW_KEYWORDS = ("preview", "readiness", "health", "catalog", "seeded", "generated_helper", "observability.alert.auto_resolved")

DEFAULT_AUDIT_SNAPSHOT_FIELDS = (
    "id",
    "slug",
    "key",
    "section_key",
    "title",
    "name",
    "label",
    "email",
    "full_name",
    "status",
    "page_type_key",
    "section_type",
    "source_type",
    "menu_area",
    "link_type",
    "url",
    "sequence",
    "control_key",
    "request_type",
    "incident_type",
    "severity",
    "effective_directive",
    "scan_type",
    "tool",
    "public_reference",
    "institution_name",
    "preferred_slug",
    "public_notice_required",
    "retention_days",
    "is_active",
    "visibility",
    "public_site_enabled",
    "maintenance_mode",
    "robots_policy",
    "updated_at",
)


def record(action, *, tenant=None, actor=None, obj=None, before=None, after=None, request=None):
    from .models import AuditLog

    ip_address = ""
    user_agent = ""
    if request is not None:
        ip_address = request.META.get("REMOTE_ADDR", "") or ""
        user_agent = request.META.get("HTTP_USER_AGENT", "") or ""

    return AuditLog.objects.create(
        tenant=tenant,
        actor_user=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        object_type=obj.__class__.__name__ if obj is not None else "",
        object_id=getattr(obj, "id", None),
        before_data=_json_safe(before),
        after_data=_json_safe(after),
        ip_address=ip_address,
        user_agent=user_agent,
    )


def audit_category_for_action(action: str) -> dict[str, str]:
    action = action or ""
    for key, item in ACTION_CATEGORY_CATALOG.items():
        if key == "system":
            continue
        if any(action.startswith(prefix) for prefix in item["prefixes"]):
            return {"key": key, "label": item["label"]}
    return {"key": "system", "label": ACTION_CATEGORY_CATALOG["system"]["label"]}


def audit_risk_for_action(action: str) -> str:
    text = (action or "").lower()
    if any(token in text for token in CRITICAL_KEYWORDS):
        return "critical"
    if any(token in text for token in HIGH_KEYWORDS):
        return "high"
    if any(token in text for token in LOW_KEYWORDS):
        return "low"
    return "medium"


def audit_action_label(action: str) -> str:
    if not action:
        return "Activity"
    label = action.replace("_", " ").replace(".", " · ")
    return " ".join(part.capitalize() for part in label.split(" "))


def audit_summary_text(action: str, *, object_type: str = "", actor_display: str = "") -> str:
    actor = actor_display or "System"
    category = audit_category_for_action(action)["label"]
    object_label = object_type or "record"
    return f"{actor} performed {audit_action_label(action)} on {object_label} ({category})."


def audit_log_catalog_payload() -> dict[str, Any]:
    return {
        "categories": [
            {
                "key": key,
                "label": item["label"],
                "description": item["description"],
                "prefixes": item["prefixes"],
            }
            for key, item in ACTION_CATEGORY_CATALOG.items()
        ],
        "risk_levels": RISK_LEVEL_CATALOG,
        "tracked_website_areas": [
            {"key": "branding", "label": "Branding and identity", "actions": ["website.branding_updated", "tenant.theme_updated"]},
            {"key": "homepage", "label": "Homepage sections", "actions": ["website.homepage_section.created", "website.homepage_section.updated", "website.homepage_sections_reordered"]},
            {"key": "pages", "label": "Structured pages", "actions": ["website.page.created", "website.page.updated", "website.page.published", "website.page_workflow.*"]},
            {"key": "navigation", "label": "Menus and footer", "actions": ["website.navigation.created", "website.footer_link.updated", "website.quick_link.created"]},
            {"key": "media", "label": "Media and documents", "actions": ["media.asset_uploaded", "document.updated"]},
            {"key": "launch", "label": "Launch centre", "actions": ["website.launch_action.open_public_site", "website.launch_action.put_under_maintenance"]},
            {"key": "subadmins", "label": "Sub-admin access", "actions": ["subadmin.access_created", "subadmin.access_updated", "subadmin.access_removed"]},
            {"key": "support", "label": "Support operations", "actions": ["support.note.created", "support.access_grant.created", "support.access_grant.updated"]},
            {"key": "observability", "label": "Observability lifecycle", "actions": ["observability.error.resolved", "observability.alert.acknowledged", "observability.alert.resolved"]},
            {"key": "billing", "label": "Billing and subscriptions", "actions": ["billing.subscription.assigned", "billing.invoice.created", "billing.limit_override.upserted"]},
            {"key": "security", "label": "Security and privacy", "actions": ["security.control.reviewed", "security.incident.created", "privacy.purpose.updated", "privacy.data_subject_request.created"]},
        ],
        "recommended_filters": [
            {"label": "Website builder changes", "category": "website"},
            {"label": "Critical public changes", "risk": "critical"},
            {"label": "User and sub-admin changes", "category": "users"},
            {"label": "Media library changes", "category": "media"},
            {"label": "Support operations", "category": "support"},
            {"label": "Observability lifecycle", "category": "observability"},
            {"label": "Billing and subscriptions", "category": "billing"},
            {"label": "Security and privacy", "category": "security"},
        ],
    }



def audit_retention_policy_payload(*, tenant=None) -> dict[str, Any]:
    """Read-only audit retention report.

    The AuditLog model is append-only, so P9 surfaces retention readiness and
    export/archive pressure without deleting accountability data. A future
    privacy/retention job can move old entries to cold storage after a formal
    policy decision.
    """

    from django.conf import settings
    from django.utils import timezone

    from .models import AuditLog

    retention_days = _setting_int("AUDIT_LOG_RETENTION_DAYS", 365)
    export_retention_days = _setting_int("AUDIT_LOG_EXPORT_RETENTION_DAYS", 90)
    cutoff = timezone.now() - timedelta(days=retention_days)
    export_cutoff = timezone.now() - timedelta(days=export_retention_days)
    queryset = AuditLog.objects.all()
    if tenant is not None:
        queryset = queryset.filter(tenant=tenant)
    return {
        "scope": "tenant" if tenant is not None else "platform",
        "tenant": {"id": str(tenant.id), "slug": tenant.slug, "name": tenant.name} if tenant is not None else None,
        "policy": {
            "append_only": True,
            "retention_days": retention_days,
            "export_retention_days": export_retention_days,
            "automatic_deletion_enabled": bool(getattr(settings, "AUDIT_LOG_AUTOMATIC_DELETION_ENABLED", False)),
            "cold_storage_required_before_delete": True,
        },
        "counts": {
            "total_logs": queryset.count(),
            "older_than_retention": queryset.filter(created_at__lt=cutoff).count(),
            "older_than_export_retention": queryset.filter(created_at__lt=export_cutoff).count(),
            "critical_logs": sum(1 for action in queryset.values_list("action", flat=True) if audit_risk_for_action(action) == "critical"),
        },
        "recommendations": [
            "Keep audit logs append-only for accountability.",
            "Export or cold-archive records older than the configured retention window before any deletion job is introduced.",
            "Review support.access_grant and launch-related critical actions before production release closeout.",
        ],
        "generated_at": timezone.now().isoformat(),
    }


def _setting_int(name: str, default: int) -> int:
    try:
        from django.conf import settings

        return int(getattr(settings, name, default))
    except (TypeError, ValueError):
        return default

def audit_snapshot(instance: Any, *, fields: list[str] | tuple[str, ...] | None = None, include_model: bool = True) -> dict[str, Any]:
    if instance is None:
        return {}
    selected_fields = tuple(fields or DEFAULT_AUDIT_SNAPSHOT_FIELDS)
    snapshot: dict[str, Any] = {}
    for field in selected_fields:
        if hasattr(instance, field):
            snapshot[field] = _json_safe(getattr(instance, field))
    # Add common foreign-key ids without expanding the related objects.
    for field in ["tenant_id", "parent_id", "page_id", "document_id", "file_asset_id", "column_id", "group_id", "created_by_id", "updated_by_id"]:
        if hasattr(instance, field):
            value = getattr(instance, field)
            if value is not None:
                snapshot[field] = _json_safe(value)
    if include_model:
        snapshot["model"] = instance.__class__.__name__
    if not snapshot:
        try:
            snapshot = _json_safe(model_to_dict(instance))
        except Exception:
            snapshot = {"id": str(getattr(instance, "id", "")), "model": instance.__class__.__name__}
    return snapshot


def _json_safe(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, (UUID, Decimal)):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(item) for item in value]
    if hasattr(value, "id"):
        return str(value.id)
    return str(value)
