from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from django.conf import settings
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.text import slugify

from apps.audit.services import audit_snapshot, record

from .models import CspViolationReport, DataSubjectRequest, DependencyScanRun, PrivacyPurposeRecord, SecurityControlAssessment, SecurityIncident


DEFAULT_SECURITY_CONTROLS: list[dict[str, Any]] = [
    {
        "control_key": "asvs-auth-session-hardening",
        "category": SecurityControlAssessment.Category.AUTHENTICATION,
        "title": "Authentication and session controls are production-ready",
        "description": "Covers invitation expiry, login lockout, session-version revocation, 2FA readiness and secure cookie settings.",
        "asvs_reference": "ASVS V2/V3",
        "severity": SecurityControlAssessment.Severity.CRITICAL,
    },
    {
        "control_key": "asvs-access-control-tenant-isolation",
        "category": SecurityControlAssessment.Category.ACCESS_CONTROL,
        "title": "Tenant isolation and object access are enforced server-side",
        "description": "Every tenant-owned API must resolve tenant server-side and avoid trusting frontend tenant ids.",
        "asvs_reference": "ASVS V4",
        "severity": SecurityControlAssessment.Severity.CRITICAL,
    },
    {
        "control_key": "asvs-input-validation-output-encoding",
        "category": SecurityControlAssessment.Category.INPUT_VALIDATION,
        "title": "Input validation and rich-content XSS controls are reviewed",
        "description": "Public website content, URLs, metadata and imported sheet content need validation before launch.",
        "asvs_reference": "ASVS V5/V14",
        "severity": SecurityControlAssessment.Severity.HIGH,
    },
    {
        "control_key": "asvs-file-upload-security",
        "category": SecurityControlAssessment.Category.FILE_UPLOAD,
        "title": "File upload guardrails are enabled",
        "description": "Checks MIME allowlists, size limits, private-by-default storage, direct-upload callback validation and malware-scan policy.",
        "asvs_reference": "ASVS V12",
        "severity": SecurityControlAssessment.Severity.CRITICAL,
    },
    {
        "control_key": "asvs-api-rate-limits",
        "category": SecurityControlAssessment.Category.API_PROTECTION,
        "title": "API rate limits and abuse controls are configured",
        "description": "Public and authenticated APIs should use throttle classes and environment-driven rate limits.",
        "asvs_reference": "ASVS V11",
        "severity": SecurityControlAssessment.Severity.HIGH,
    },
    {
        "control_key": "headers-csp-cookies-cors",
        "category": SecurityControlAssessment.Category.CONFIGURATION,
        "title": "Security headers, CORS and cookie flags are release-gated",
        "description": "CSP, HSTS, secure cookies, frame policy, referrer policy and CORS origins must be explicit in production.",
        "asvs_reference": "ASVS V14",
        "severity": SecurityControlAssessment.Severity.CRITICAL,
    },
    {
        "control_key": "privacy-dpdp-inventory-retention",
        "category": SecurityControlAssessment.Category.PRIVACY,
        "title": "Privacy purpose inventory and retention policy exist",
        "description": "Maps personal data purposes, retention periods, public notice requirements and data-subject request handling.",
        "asvs_reference": "DPDP 2023",
        "severity": SecurityControlAssessment.Severity.HIGH,
    },
    {
        "control_key": "audit-logging-incident-response",
        "category": SecurityControlAssessment.Category.LOGGING,
        "title": "Audit logging and incident response workflow are operational",
        "description": "Critical admin actions, support access and security incidents must be traceable and retained.",
        "asvs_reference": "ASVS V7",
        "severity": SecurityControlAssessment.Severity.HIGH,
    },
]

DEFAULT_PRIVACY_PURPOSES: list[dict[str, Any]] = [
    {
        "key": "tenant-user-administration",
        "name": "Institution user administration",
        "purpose": "Create accounts, memberships, roles, invitations, email verification and access-control decisions for institution staff and administrators.",
        "data_categories": ["name", "email", "phone", "designation", "role", "login security state"],
        "data_subjects": ["institution administrators", "faculty", "staff"],
        "legal_basis": "Service administration and legitimate institutional operation",
        "retention_days": 365,
        "systems": ["accounts", "rbac", "audit"],
        "owner": "Institution administrator",
        "status": PrivacyPurposeRecord.Status.ACTIVE,
    },
    {
        "key": "public-website-analytics",
        "name": "Public website analytics",
        "purpose": "Measure public page views, downloads, searches and no-result searches without storing raw visitor IP addresses.",
        "data_categories": ["hashed visitor IP", "user agent", "path", "event metadata"],
        "data_subjects": ["public website visitors"],
        "legal_basis": "Service improvement and public website operations",
        "retention_days": 180,
        "systems": ["observability", "public_site", "search"],
        "owner": "Institution administrator",
        "status": PrivacyPurposeRecord.Status.ACTIVE,
    },
    {
        "key": "document-media-governance",
        "name": "Document and media governance",
        "purpose": "Maintain public and private files, ownership, review reminders, access grants and audit trails for institutional documents.",
        "data_categories": ["document metadata", "uploader", "owner", "access grant", "download event"],
        "data_subjects": ["staff", "faculty", "students where documents include student data"],
        "legal_basis": "Institutional record management",
        "retention_days": 365,
        "systems": ["documents", "notifications", "audit"],
        "owner": "Institution administrator",
        "status": PrivacyPurposeRecord.Status.ACTIVE,
    },
]

BLOCKING_CONTROL_STATUSES = {SecurityControlAssessment.Status.BLOCKED, SecurityControlAssessment.Status.NOT_STARTED}
WARNING_CONTROL_STATUSES = {SecurityControlAssessment.Status.IN_PROGRESS, SecurityControlAssessment.Status.WARNING}
OPEN_DSR_STATUSES = {
    DataSubjectRequest.Status.RECEIVED,
    DataSubjectRequest.Status.VERIFYING,
    DataSubjectRequest.Status.IN_PROGRESS,
    DataSubjectRequest.Status.WAITING_ON_REQUESTER,
}
OPEN_INCIDENT_STATUSES = {
    SecurityIncident.Status.OPEN,
    SecurityIncident.Status.TRIAGED,
    SecurityIncident.Status.CONTAINED,
    SecurityIncident.Status.MONITORING,
}


PRODUCTION_ENVIRONMENT_CHECKS: list[dict[str, Any]] = [
    {
        "key": "deployment_environment_declared",
        "category": "runtime",
        "label": "Deployment environment is declared",
        "severity": "high",
        "description": "DEPLOYMENT_ENVIRONMENT should be set to staging or production before release checks are treated as authoritative.",
    },
    {
        "key": "release_identifier_declared",
        "category": "runtime",
        "label": "Release identifier is declared",
        "severity": "medium",
        "description": "DEPLOYMENT_RELEASE_ID gives support, audit and rollback teams a shared release reference.",
    },
    {
        "key": "secret_key_not_default",
        "category": "django",
        "label": "Django secret key is non-default",
        "severity": "critical",
        "description": "DJANGO_SECRET_KEY must be unique per environment and never use the local development fallback.",
    },
    {
        "key": "debug_disabled",
        "category": "django",
        "label": "Django DEBUG is disabled",
        "severity": "critical",
        "description": "DEBUG must remain false for every internet-facing environment.",
    },
    {
        "key": "allowed_hosts_explicit",
        "category": "network",
        "label": "Allowed hosts are explicit",
        "severity": "critical",
        "description": "DJANGO_ALLOWED_HOSTS should list exact API/admin hosts; wildcard hosts are not acceptable for production.",
    },
    {
        "key": "cors_origins_https",
        "category": "network",
        "label": "CORS origins are HTTPS and explicit",
        "severity": "high",
        "description": "CORS_ALLOWED_ORIGINS should list only trusted HTTPS frontend origins.",
    },
    {
        "key": "csrf_trusted_origins_configured",
        "category": "network",
        "label": "CSRF trusted origins are configured",
        "severity": "high",
        "description": "CSRF_TRUSTED_ORIGINS should include the production frontend/admin origins when cookie-based admin flows are enabled.",
    },
    {
        "key": "frontend_base_url_https",
        "category": "network",
        "label": "Frontend base URL uses HTTPS",
        "severity": "high",
        "description": "FRONTEND_BASE_URL is used in invitation, verification and public-link flows and should be HTTPS in production.",
    },
    {
        "key": "platform_base_domain_declared",
        "category": "domains",
        "label": "Platform base domain is declared",
        "severity": "high",
        "description": "PLATFORM_BASE_DOMAIN must match the DNS zone used for tenant fallback domains.",
    },
    {
        "key": "postgres_not_local_defaults",
        "category": "database",
        "label": "PostgreSQL settings are not local defaults",
        "severity": "critical",
        "description": "POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD and POSTGRES_HOST should point to a managed production database.",
    },
    {
        "key": "redis_url_declared",
        "category": "cache_jobs",
        "label": "Redis URL is declared",
        "severity": "high",
        "description": "REDIS_URL backs Celery and operational queues; it should be explicit in staging/production.",
    },
    {
        "key": "media_storage_not_local",
        "category": "storage",
        "label": "Media storage is non-local",
        "severity": "high",
        "description": "Production media should use a durable object-storage backend, not container-local disk.",
    },
    {
        "key": "media_bucket_declared",
        "category": "storage",
        "label": "Media bucket is declared",
        "severity": "high",
        "description": "The active media provider should have a bucket/container configured before public launch.",
    },
    {
        "key": "https_cookie_hsts_ready",
        "category": "transport_security",
        "label": "HTTPS, secure cookies and HSTS are release-ready",
        "severity": "critical",
        "description": "SSL redirect, HSTS and Secure cookie flags should be enabled behind the final HTTPS proxy.",
    },
    {
        "key": "hash_salts_separate",
        "category": "privacy",
        "label": "Analytics and privacy hash salts are separate from SECRET_KEY",
        "severity": "high",
        "description": "Pseudonymous hashes should use separate rotation-aware salts, not the Django SECRET_KEY fallback.",
    },
    {
        "key": "observability_enabled",
        "category": "operations",
        "label": "Observability is enabled",
        "severity": "high",
        "description": "API telemetry, error records and health reports should remain enabled after launch.",
    },
    {
        "key": "public_analytics_enabled",
        "category": "operations",
        "label": "Public analytics is enabled",
        "severity": "medium",
        "description": "Privacy-conscious public analytics should remain enabled unless a tenant policy explicitly disables it.",
    },
    {
        "key": "support_impersonation_disabled",
        "category": "support_security",
        "label": "Support impersonation remains disabled",
        "severity": "critical",
        "description": "Support grants are auditable approval records; real impersonation must remain off until a separate reviewed feature exists.",
    },
    {
        "key": "audit_retention_declared",
        "category": "audit",
        "label": "Audit retention is declared",
        "severity": "high",
        "description": "AUDIT_LOG_RETENTION_DAYS should satisfy the institution support and legal retention policy.",
    },
]


def normalize_email(value: str | None) -> str:
    return (value or "").strip().lower()


def hash_identifier(value: str | None, *, salt: str | None = None) -> str:
    normalized = (value or "").strip().lower()
    material = f"{salt or settings.SECRET_KEY}:{normalized}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()


def seed_security_controls(*, tenant=None, actor=None) -> list[SecurityControlAssessment]:
    scope = SecurityControlAssessment.Scope.TENANT if tenant is not None else SecurityControlAssessment.Scope.PLATFORM
    controls = []
    for item in DEFAULT_SECURITY_CONTROLS:
        obj, created = SecurityControlAssessment.objects.update_or_create(
            tenant=tenant,
            scope=scope,
            control_key=item["control_key"],
            defaults={
                "category": item["category"],
                "title": item["title"],
                "description": item.get("description", ""),
                "asvs_reference": item.get("asvs_reference", ""),
                "severity": item.get("severity", SecurityControlAssessment.Severity.MEDIUM),
                "status": SecurityControlAssessment.Status.NOT_STARTED,
            } if False else {
                "category": item["category"],
                "title": item["title"],
                "description": item.get("description", ""),
                "asvs_reference": item.get("asvs_reference", ""),
                "severity": item.get("severity", SecurityControlAssessment.Severity.MEDIUM),
            },
        )
        controls.append(obj)
        if created:
            record("security.control.seeded", tenant=tenant, actor=actor, obj=obj, after=audit_snapshot(obj))
    return controls


def seed_privacy_purposes(*, tenant, actor=None) -> list[PrivacyPurposeRecord]:
    purposes = []
    for item in DEFAULT_PRIVACY_PURPOSES:
        obj, created = PrivacyPurposeRecord.objects.update_or_create(
            tenant=tenant,
            key=item["key"],
            defaults={
                "name": item["name"],
                "purpose": item["purpose"],
                "data_categories": item.get("data_categories", []),
                "data_subjects": item.get("data_subjects", []),
                "legal_basis": item.get("legal_basis", ""),
                "retention_days": item.get("retention_days", 365),
                "systems": item.get("systems", []),
                "third_parties": item.get("third_parties", []),
                "cross_border_transfer": item.get("cross_border_transfer", False),
                "public_notice_required": item.get("public_notice_required", True),
                "status": item.get("status", PrivacyPurposeRecord.Status.ACTIVE),
                "owner": item.get("owner", ""),
            },
        )
        purposes.append(obj)
        if created:
            record("privacy.purpose.seeded", tenant=tenant, actor=actor, obj=obj, after=audit_snapshot(obj))
    return purposes


def update_security_control(control: SecurityControlAssessment, *, actor=None, data: dict[str, Any] | None = None) -> SecurityControlAssessment:
    before = audit_snapshot(control)
    payload = data or {}
    mutable_fields = ["status", "evidence", "owner", "remediation_notes", "due_at", "severity"]
    for field in mutable_fields:
        if field in payload:
            setattr(control, field, payload[field])
    control.last_reviewed_at = timezone.now()
    control.reviewed_by = actor if getattr(actor, "is_authenticated", False) else None
    control.save(update_fields=[*mutable_fields, "last_reviewed_at", "reviewed_by", "updated_at"])
    record("security.control.reviewed", tenant=control.tenant, actor=actor, obj=control, before=before, after=audit_snapshot(control))
    return control


def create_privacy_purpose(*, tenant, actor=None, data: dict[str, Any]) -> PrivacyPurposeRecord:
    key = data.get("key") or slugify(data.get("name") or "privacy-purpose")
    obj = PrivacyPurposeRecord.objects.create(
        tenant=tenant,
        key=key,
        name=data.get("name") or key.replace("-", " ").title(),
        purpose=data.get("purpose") or "",
        data_categories=data.get("data_categories") or [],
        data_subjects=data.get("data_subjects") or [],
        legal_basis=data.get("legal_basis") or "",
        retention_days=int(data.get("retention_days") or 365),
        systems=data.get("systems") or [],
        third_parties=data.get("third_parties") or [],
        cross_border_transfer=bool(data.get("cross_border_transfer", False)),
        public_notice_required=bool(data.get("public_notice_required", True)),
        status=data.get("status") or PrivacyPurposeRecord.Status.DRAFT,
        owner=data.get("owner") or "",
    )
    record("privacy.purpose.created", tenant=tenant, actor=actor, obj=obj, after=audit_snapshot(obj))
    return obj


def update_privacy_purpose(obj: PrivacyPurposeRecord, *, actor=None, data: dict[str, Any]) -> PrivacyPurposeRecord:
    before = audit_snapshot(obj)
    mutable_fields = [
        "name", "purpose", "data_categories", "data_subjects", "legal_basis", "retention_days",
        "systems", "third_parties", "cross_border_transfer", "public_notice_required", "status", "owner",
    ]
    for field in mutable_fields:
        if field in data:
            setattr(obj, field, data[field])
    if data.get("mark_reviewed"):
        obj.last_reviewed_at = timezone.now()
        obj.reviewed_by = actor if getattr(actor, "is_authenticated", False) else None
        mutable_fields += ["last_reviewed_at", "reviewed_by"]
    obj.save(update_fields=[*set(mutable_fields), "updated_at"])
    record("privacy.purpose.updated", tenant=obj.tenant, actor=actor, obj=obj, before=before, after=audit_snapshot(obj))
    return obj


def create_data_subject_request(*, tenant, actor=None, data: dict[str, Any]) -> DataSubjectRequest:
    email = normalize_email(data.get("requester_email"))
    if not email:
        raise ValueError("requester_email is required.")
    due_days = int(getattr(settings, "PRIVACY_DSR_DUE_DAYS", 30))
    obj = DataSubjectRequest.objects.create(
        tenant=tenant,
        request_type=data.get("request_type") or DataSubjectRequest.RequestType.ACCESS,
        status=data.get("status") or DataSubjectRequest.Status.RECEIVED,
        requester_email_hash=hash_identifier(email, salt=getattr(settings, "PRIVACY_IDENTIFIER_HASH_SALT", settings.SECRET_KEY)),
        requester_email_normalized=email if getattr(settings, "PRIVACY_STORE_REQUESTER_EMAIL", False) else "",
        summary=data.get("summary") or "",
        verification_notes=data.get("verification_notes") or "",
        response_notes=data.get("response_notes") or "",
        due_at=timezone.now() + timedelta(days=due_days),
        created_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    record("privacy.data_subject_request.created", tenant=tenant, actor=actor, obj=obj, after={**audit_snapshot(obj), "requester_email_hash": obj.requester_email_hash})
    return obj


def update_data_subject_request(obj: DataSubjectRequest, *, actor=None, data: dict[str, Any]) -> DataSubjectRequest:
    before = audit_snapshot(obj)
    mutable_fields = ["status", "verification_notes", "response_notes", "summary"]
    for field in mutable_fields:
        if field in data:
            setattr(obj, field, data[field])
    if "assigned_to" in data:
        obj.assigned_to = data["assigned_to"]
        mutable_fields.append("assigned_to")
    if obj.status == DataSubjectRequest.Status.COMPLETED and obj.completed_at is None:
        obj.completed_at = timezone.now()
        mutable_fields.append("completed_at")
    obj.save(update_fields=[*set(mutable_fields), "updated_at"])
    record("privacy.data_subject_request.updated", tenant=obj.tenant, actor=actor, obj=obj, before=before, after=audit_snapshot(obj))
    return obj


def create_security_incident(*, tenant=None, actor=None, data: dict[str, Any]) -> SecurityIncident:
    title = (data.get("title") or "").strip()
    if not title:
        raise ValueError("title is required.")
    obj = SecurityIncident.objects.create(
        tenant=tenant,
        incident_type=data.get("incident_type") or SecurityIncident.IncidentType.SECURITY,
        severity=data.get("severity") or SecurityIncident.Severity.MEDIUM,
        status=data.get("status") or SecurityIncident.Status.OPEN,
        title=title,
        summary=data.get("summary") or "",
        impact=data.get("impact") or "",
        containment_notes=data.get("containment_notes") or "",
        root_cause=data.get("root_cause") or "",
        breach_notification_required=bool(data.get("breach_notification_required", False)),
        detected_at=timezone.now(),
        reported_by=actor if getattr(actor, "is_authenticated", False) else None,
        owner=actor if getattr(actor, "is_authenticated", False) else None,
        metadata=data.get("metadata") or {},
    )
    record("security.incident.created", tenant=tenant, actor=actor, obj=obj, after=audit_snapshot(obj))
    return obj


def update_security_incident(obj: SecurityIncident, *, actor=None, data: dict[str, Any]) -> SecurityIncident:
    before = audit_snapshot(obj)
    mutable_fields = [
        "incident_type", "severity", "status", "title", "summary", "impact", "containment_notes",
        "root_cause", "breach_notification_required", "metadata",
    ]
    for field in mutable_fields:
        if field in data:
            setattr(obj, field, data[field])
    if obj.status in {SecurityIncident.Status.RESOLVED, SecurityIncident.Status.FALSE_POSITIVE} and obj.resolved_at is None:
        obj.resolved_at = timezone.now()
        mutable_fields.append("resolved_at")
    obj.save(update_fields=[*set(mutable_fields), "updated_at"])
    record("security.incident.updated", tenant=obj.tenant, actor=actor, obj=obj, before=before, after=audit_snapshot(obj))
    return obj


def security_header_policy_payload() -> dict[str, Any]:
    return {
        "enabled": bool(getattr(settings, "SECURITY_HEADERS_ENABLED", True)),
        "content_security_policy": getattr(settings, "SECURITY_CONTENT_SECURITY_POLICY", ""),
        "content_security_policy_report_only": bool(getattr(settings, "SECURITY_CSP_REPORT_ONLY", False)),
        "content_security_policy_report_uri": getattr(settings, "SECURITY_CSP_REPORT_URI", "/api/v1/security/csp-reports/"),
        "content_security_policy_reports_enabled": bool(getattr(settings, "SECURITY_CSP_REPORTS_ENABLED", True)),
        "referrer_policy": getattr(settings, "SECURITY_REFERRER_POLICY", "strict-origin-when-cross-origin"),
        "permissions_policy": getattr(settings, "SECURITY_PERMISSIONS_POLICY", ""),
        "cross_origin_opener_policy": getattr(settings, "SECURITY_CROSS_ORIGIN_OPENER_POLICY", "same-origin"),
        "x_content_type_options": "nosniff",
        "x_frame_options": getattr(settings, "X_FRAME_OPTIONS", "DENY"),
        "https": {
            "ssl_redirect": bool(getattr(settings, "SECURE_SSL_REDIRECT", False)),
            "hsts_seconds": int(getattr(settings, "SECURE_HSTS_SECONDS", 0) or 0),
            "session_cookie_secure": bool(getattr(settings, "SESSION_COOKIE_SECURE", False)),
            "csrf_cookie_secure": bool(getattr(settings, "CSRF_COOKIE_SECURE", False)),
        },
        "cors_allowed_origins_count": len(getattr(settings, "CORS_ALLOWED_ORIGINS", []) or []),
    }


def configuration_security_report() -> dict[str, Any]:
    """Read-only release-gate view of security-sensitive Django settings."""

    checks = []

    def add(key: str, label: str, passing: bool, severity: str, detail: str = ""):
        checks.append({"key": key, "label": label, "passing": bool(passing), "severity": severity, "detail": detail})

    secret = getattr(settings, "SECRET_KEY", "") or ""
    add("debug_disabled", "DEBUG is disabled", not bool(getattr(settings, "DEBUG", False)), "critical")
    add("secret_key_changed", "DJANGO_SECRET_KEY is not the local default", "dev-insecure" not in secret and len(secret) >= 32, "critical")
    add("allowed_hosts_configured", "ALLOWED_HOSTS is explicit", bool(getattr(settings, "ALLOWED_HOSTS", [])), "critical")
    add("secure_ssl_redirect", "HTTPS redirect is configurable/enabled for production", bool(getattr(settings, "SECURE_SSL_REDIRECT", False)), "high")
    add("hsts_configured", "HSTS is configured", int(getattr(settings, "SECURE_HSTS_SECONDS", 0) or 0) >= 31536000, "high")
    add("session_cookie_secure", "Session cookie uses Secure flag", bool(getattr(settings, "SESSION_COOKIE_SECURE", False)), "critical")
    add("csrf_cookie_secure", "CSRF cookie uses Secure flag", bool(getattr(settings, "CSRF_COOKIE_SECURE", False)), "critical")
    add("cors_origins_configured", "CORS allowed origins are explicit", bool(getattr(settings, "CORS_ALLOWED_ORIGINS", [])), "high")
    add("security_headers_enabled", "Security headers middleware is enabled", bool(getattr(settings, "SECURITY_HEADERS_ENABLED", True)), "high")
    add("csp_configured", "Content Security Policy is configured", bool(getattr(settings, "SECURITY_CONTENT_SECURITY_POLICY", "")), "high")
    add("api_throttles_configured", "DRF throttle rates are configured", bool(settings.REST_FRAMEWORK.get("DEFAULT_THROTTLE_RATES")), "high")
    add("csp_reporting_enabled", "CSP violation reporting endpoint is enabled", bool(getattr(settings, "SECURITY_CSP_REPORTS_ENABLED", True)), "medium")
    add("dependency_scan_wrapper_configured", "Dependency scan wrapper is configured", int(getattr(settings, "SECURITY_DEPENDENCY_SCAN_TIMEOUT_SECONDS", 0) or 0) > 0, "medium")
    add("public_analytics_salt_separate", "Public analytics hash salt is not raw SECRET_KEY", getattr(settings, "PUBLIC_ANALYTICS_IP_HASH_SALT", "") != secret, "medium")
    add("privacy_identifier_salt_separate", "Privacy identifier hash salt is not raw SECRET_KEY", getattr(settings, "PRIVACY_IDENTIFIER_HASH_SALT", "") != secret, "medium")

    blockers = [item for item in checks if not item["passing"] and item["severity"] == "critical"]
    warnings = [item for item in checks if not item["passing"] and item["severity"] != "critical"]
    return {
        "ready": not blockers,
        "score": round(100 * (len([item for item in checks if item["passing"]]) / max(1, len(checks))), 2),
        "checks": checks,
        "blockers": blockers,
        "warnings": warnings,
        "headers": security_header_policy_payload(),
        "generated_at": timezone.now().isoformat(),
    }


def privacy_inventory_payload(*, tenant) -> dict[str, Any]:
    purposes = PrivacyPurposeRecord.objects.for_tenant(tenant)
    dsrs = DataSubjectRequest.objects.for_tenant(tenant)
    now = timezone.now()
    return {
        "tenant": {"id": str(tenant.id), "slug": tenant.slug, "name": tenant.name},
        "purpose_summary": dict(purposes.values_list("status").annotate(count=Count("id"))),
        "purposes": [_privacy_purpose_payload(item) for item in purposes.order_by("name")[:200]],
        "data_subject_requests": {
            "summary": dict(dsrs.values_list("status").annotate(count=Count("id"))),
            "open": dsrs.filter(status__in=OPEN_DSR_STATUSES).count(),
            "overdue": dsrs.filter(status__in=OPEN_DSR_STATUSES, due_at__lt=now).count(),
            "recent": [_dsr_payload(item) for item in dsrs.order_by("-created_at")[:50]],
        },
        "policy": {
            "due_days": int(getattr(settings, "PRIVACY_DSR_DUE_DAYS", 30)),
            "store_requester_email": bool(getattr(settings, "PRIVACY_STORE_REQUESTER_EMAIL", False)),
            "raw_requester_email_default": "not stored" if not getattr(settings, "PRIVACY_STORE_REQUESTER_EMAIL", False) else "stored by configuration",
            "identifier_hashing": "sha256 with configured salt",
        },
        "generated_at": now.isoformat(),
    }


def tenant_security_privacy_overview(*, tenant) -> dict[str, Any]:
    controls = SecurityControlAssessment.objects.filter(Q(scope=SecurityControlAssessment.Scope.PLATFORM, tenant__isnull=True) | Q(scope=SecurityControlAssessment.Scope.TENANT, tenant=tenant))
    incidents = SecurityIncident.objects.filter(Q(tenant=tenant) | Q(tenant__isnull=True))
    purposes = PrivacyPurposeRecord.objects.for_tenant(tenant)
    dsrs = DataSubjectRequest.objects.for_tenant(tenant)
    config_report = configuration_security_report()
    control_counts = dict(controls.values_list("status").annotate(count=Count("id")))
    blockers = []
    warnings = []
    if config_report["blockers"]:
        blockers.append("Critical security configuration blockers exist.")
    if controls.filter(status__in=BLOCKING_CONTROL_STATUSES, severity__in=[SecurityControlAssessment.Severity.CRITICAL, SecurityControlAssessment.Severity.HIGH]).exists():
        blockers.append("Critical/high security controls are not passing.")
    if not purposes.filter(status=PrivacyPurposeRecord.Status.ACTIVE).exists():
        blockers.append("No active privacy purpose inventory exists for this institution.")
    if dsrs.filter(status__in=OPEN_DSR_STATUSES, due_at__lt=timezone.now()).exists():
        blockers.append("Overdue privacy requests exist.")
    if incidents.filter(status__in=OPEN_INCIDENT_STATUSES, severity__in=[SecurityIncident.Severity.CRITICAL, SecurityIncident.Severity.HIGH]).exists():
        blockers.append("Open high/critical security incidents exist.")
    if config_report["warnings"]:
        warnings.append("Security configuration warnings exist.")
    if controls.filter(status__in=WARNING_CONTROL_STATUSES).exists():
        warnings.append("Some security controls remain in warning or in-progress state.")

    return {
        "tenant": {"id": str(tenant.id), "slug": tenant.slug, "name": tenant.name},
        "status": "blocked" if blockers else "warning" if warnings else "ready",
        "configuration": config_report,
        "controls": {
            "summary": control_counts,
            "total": controls.count(),
            "blocking": controls.filter(status__in=BLOCKING_CONTROL_STATUSES).count(),
            "warnings": controls.filter(status__in=WARNING_CONTROL_STATUSES).count(),
            "items": [_control_payload(item) for item in controls.order_by("scope", "category", "control_key")[:200]],
        },
        "privacy": privacy_inventory_payload(tenant=tenant),
        "incidents": {
            "summary": dict(incidents.values_list("status").annotate(count=Count("id"))),
            "open_high_or_critical": incidents.filter(status__in=OPEN_INCIDENT_STATUSES, severity__in=[SecurityIncident.Severity.CRITICAL, SecurityIncident.Severity.HIGH]).count(),
            "items": [_incident_payload(item) for item in incidents.order_by("-created_at")[:100]],
        },
        "blockers": blockers,
        "warnings": warnings,
        "generated_at": timezone.now().isoformat(),
    }


def platform_security_privacy_overview(*, limit=100) -> dict[str, Any]:
    from apps.tenants.models import Tenant

    config_report = configuration_security_report()
    platform_controls = SecurityControlAssessment.objects.filter(scope=SecurityControlAssessment.Scope.PLATFORM, tenant__isnull=True)
    tenants = []
    for tenant in Tenant.objects.order_by("name")[:limit]:
        overview = tenant_security_privacy_overview(tenant=tenant)
        tenants.append({
            "tenant": overview["tenant"],
            "status": overview["status"],
            "blockers": overview["blockers"],
            "warnings": overview["warnings"],
            "open_privacy_requests": overview["privacy"]["data_subject_requests"]["open"],
            "open_incidents": overview["incidents"].get("open_high_or_critical", 0),
        })
    return {
        "configuration": config_report,
        "platform_controls": {
            "summary": dict(platform_controls.values_list("status").annotate(count=Count("id"))),
            "items": [_control_payload(item) for item in platform_controls[:200]],
        },
        "tenants": tenants,
        "summary": {
            "tenants": len(tenants),
            "blocked_tenants": sum(1 for item in tenants if item["status"] == "blocked"),
            "warning_tenants": sum(1 for item in tenants if item["status"] == "warning"),
        },
        "generated_at": timezone.now().isoformat(),
    }


def _control_payload(item: SecurityControlAssessment) -> dict[str, Any]:
    return {
        "id": str(item.id),
        "scope": item.scope,
        "tenant_id": str(item.tenant_id) if item.tenant_id else None,
        "control_key": item.control_key,
        "category": item.category,
        "title": item.title,
        "description": item.description,
        "asvs_reference": item.asvs_reference,
        "severity": item.severity,
        "status": item.status,
        "evidence": item.evidence,
        "owner": item.owner,
        "remediation_notes": item.remediation_notes,
        "due_at": item.due_at.isoformat() if item.due_at else None,
        "last_reviewed_at": item.last_reviewed_at.isoformat() if item.last_reviewed_at else None,
        "updated_at": item.updated_at.isoformat(),
    }


def _privacy_purpose_payload(item: PrivacyPurposeRecord) -> dict[str, Any]:
    return {
        "id": str(item.id),
        "key": item.key,
        "name": item.name,
        "purpose": item.purpose,
        "data_categories": item.data_categories,
        "data_subjects": item.data_subjects,
        "legal_basis": item.legal_basis,
        "retention_days": item.retention_days,
        "systems": item.systems,
        "third_parties": item.third_parties,
        "cross_border_transfer": item.cross_border_transfer,
        "public_notice_required": item.public_notice_required,
        "status": item.status,
        "owner": item.owner,
        "last_reviewed_at": item.last_reviewed_at.isoformat() if item.last_reviewed_at else None,
        "updated_at": item.updated_at.isoformat(),
    }


def _dsr_payload(item: DataSubjectRequest) -> dict[str, Any]:
    return {
        "id": str(item.id),
        "request_type": item.request_type,
        "status": item.status,
        "requester_email_hash": item.requester_email_hash,
        "requester_email_normalized": item.requester_email_normalized,
        "summary": item.summary,
        "due_at": item.due_at.isoformat() if item.due_at else None,
        "completed_at": item.completed_at.isoformat() if item.completed_at else None,
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
    }


def _incident_payload(item: SecurityIncident) -> dict[str, Any]:
    return {
        "id": str(item.id),
        "tenant_id": str(item.tenant_id) if item.tenant_id else None,
        "incident_type": item.incident_type,
        "severity": item.severity,
        "status": item.status,
        "title": item.title,
        "summary": item.summary,
        "impact": item.impact,
        "containment_notes": item.containment_notes,
        "root_cause": item.root_cause,
        "breach_notification_required": item.breach_notification_required,
        "detected_at": item.detected_at.isoformat() if item.detected_at else None,
        "resolved_at": item.resolved_at.isoformat() if item.resolved_at else None,
        "metadata": item.metadata,
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
    }


def _truncate(value: Any, limit: int = 2048) -> str:
    text = "" if value is None else str(value)
    return text[:limit]


def _client_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "") if request is not None else ""
    if forwarded:
        return forwarded.split(",", 1)[0].strip()
    return request.META.get("REMOTE_ADDR", "") if request is not None else ""


def normalize_csp_report_payload(payload: dict[str, Any] | None) -> dict[str, Any]:
    """Normalize legacy CSP reports and Reporting API reports into one shape."""

    data = dict(payload or {})
    if "csp-report" in data and isinstance(data["csp-report"], dict):
        body = dict(data["csp-report"])
        body.setdefault("report_format", "csp-report")
        return body
    if data.get("type") == "csp-violation" and isinstance(data.get("body"), dict):
        body = dict(data["body"])
        body.setdefault("report_format", "reporting-api")
        body.setdefault("disposition", data.get("disposition") or body.get("disposition") or "report")
        return body
    if isinstance(data.get("body"), dict):
        body = dict(data["body"])
        body.setdefault("report_format", data.get("type") or "reporting-api")
        return body
    data.setdefault("report_format", "raw-json")
    return data


def record_csp_violation_report(*, request=None, tenant=None, payload: dict[str, Any] | None = None) -> CspViolationReport:
    """Persist one CSP report without storing raw visitor IP or user agent."""

    normalized = normalize_csp_report_payload(payload)
    sample_limit = int(getattr(settings, "SECURITY_CSP_REPORT_SAMPLE_MAX_LENGTH", 512))
    salt = getattr(settings, "PRIVACY_IDENTIFIER_HASH_SALT", settings.SECRET_KEY)
    user_agent = request.META.get("HTTP_USER_AGENT", "") if request is not None else ""
    ip = _client_ip(request)
    obj = CspViolationReport.objects.create(
        tenant=tenant,
        disposition=_truncate(normalized.get("disposition") or "", 32),
        effective_directive=_truncate(normalized.get("effective-directive") or normalized.get("effective_directive") or "", 160),
        violated_directive=_truncate(normalized.get("violated-directive") or normalized.get("violated_directive") or "", 240),
        blocked_uri=_truncate(normalized.get("blocked-uri") or normalized.get("blocked_uri") or "", 2000),
        document_uri=_truncate(normalized.get("document-uri") or normalized.get("document_uri") or normalized.get("url") or "", 2000),
        referrer=_truncate(normalized.get("referrer") or "", 2000),
        source_file=_truncate(normalized.get("source-file") or normalized.get("source_file") or "", 2000),
        line_number=_positive_int_or_none(normalized.get("line-number") or normalized.get("line_number")),
        column_number=_positive_int_or_none(normalized.get("column-number") or normalized.get("column_number")),
        user_agent_hash=hash_identifier(user_agent, salt=salt) if user_agent else "",
        ip_hash=hash_identifier(ip, salt=salt) if ip else "",
        sample=_truncate(normalized.get("sample") or normalized.get("script-sample") or "", sample_limit),
        raw_report={"normalized": normalized, "received_format": normalized.get("report_format", "raw-json")},
    )
    return obj


def update_csp_violation_report(obj: CspViolationReport, *, actor=None, data: dict[str, Any] | None = None) -> CspViolationReport:
    before = audit_snapshot(obj)
    payload = data or {}
    mutable_fields = ["status"]
    if "status" in payload:
        obj.status = payload["status"]
    if payload.get("reviewed") or obj.status in {CspViolationReport.Status.REVIEWED, CspViolationReport.Status.IGNORED}:
        obj.reviewed_at = timezone.now()
        obj.reviewed_by = actor if getattr(actor, "is_authenticated", False) else None
        mutable_fields += ["reviewed_at", "reviewed_by"]
    obj.save(update_fields=[*set(mutable_fields), "updated_at"])
    record("security.csp_report.updated", tenant=obj.tenant, actor=actor, obj=obj, before=before, after=audit_snapshot(obj))
    return obj


def csp_report_summary(*, tenant=None, days: int | None = None, limit: int = 100) -> dict[str, Any]:
    days = int(days or getattr(settings, "SECURITY_CSP_REPORT_WINDOW_DAYS", 14))
    since = timezone.now() - timedelta(days=days)
    queryset = CspViolationReport.objects.filter(created_at__gte=since)
    if tenant is not None:
        queryset = queryset.filter(tenant=tenant)
    directive_counts = list(
        queryset.exclude(effective_directive="")
        .values("effective_directive")
        .annotate(count=Count("id"))
        .order_by("-count", "effective_directive")[:20]
    )
    blocked_uri_counts = list(
        queryset.exclude(blocked_uri="")
        .values("blocked_uri")
        .annotate(count=Count("id"))
        .order_by("-count", "blocked_uri")[:20]
    )
    return {
        "window_days": days,
        "summary": dict(queryset.values_list("status").annotate(count=Count("id"))),
        "total": queryset.count(),
        "new": queryset.filter(status=CspViolationReport.Status.NEW).count(),
        "top_directives": directive_counts,
        "top_blocked_uris": blocked_uri_counts,
        "recent": [_csp_report_payload(item) for item in queryset.order_by("-created_at")[:limit]],
        "policy": {
            "enabled": bool(getattr(settings, "SECURITY_CSP_REPORTS_ENABLED", True)),
            "report_only": bool(getattr(settings, "SECURITY_CSP_REPORT_ONLY", False)),
            "report_uri": getattr(settings, "SECURITY_CSP_REPORT_URI", "/api/v1/security/csp-reports/"),
            "retention_days": int(getattr(settings, "SECURITY_CSP_REPORT_RETENTION_DAYS", 90)),
        },
        "generated_at": timezone.now().isoformat(),
    }


def dependency_manifest_status(*, root: Path | None = None) -> dict[str, Any]:
    root = root or Path(settings.BASE_DIR).resolve().parents[1]
    manifests = [
        {"key": "backend_requirements_base", "path": "apps/api/requirements/base.txt", "type": "python", "exists": (root / "apps/api/requirements/base.txt").exists()},
        {"key": "backend_requirements_production", "path": "apps/api/requirements/production.txt", "type": "python", "exists": (root / "apps/api/requirements/production.txt").exists()},
        {"key": "frontend_package", "path": "apps/web/package.json", "type": "node", "exists": (root / "apps/web/package.json").exists()},
        {"key": "frontend_lockfile", "path": "apps/web/package-lock.json", "type": "node", "exists": (root / "apps/web/package-lock.json").exists()},
    ]
    return {
        "root": str(root),
        "manifests": manifests,
        "missing": [item for item in manifests if not item["exists"]],
        "tools": {
            "pip_audit": bool(shutil.which("pip-audit")),
            "npm": bool(shutil.which("npm")),
        },
    }


def dependency_scan_command(scan_type: str) -> tuple[str, list[str], list[str]]:
    root = Path(settings.BASE_DIR).resolve().parents[1]
    if scan_type == DependencyScanRun.ScanType.BACKEND:
        manifest = root / "apps/api/requirements/production.txt"
        return "pip-audit", ["pip-audit", "-r", str(manifest), "--format", "json"], [str(manifest.relative_to(root))]
    if scan_type == DependencyScanRun.ScanType.FRONTEND:
        manifest = root / "apps/web/package-lock.json"
        return "npm", ["npm", "audit", "--json", "--package-lock-only"], [str(manifest.relative_to(root))]
    return "manual", [], [item["path"] for item in dependency_manifest_status(root=root)["manifests"] if item["exists"]]


def run_dependency_scan(*, scan_type: str = DependencyScanRun.ScanType.ALL, actor=None, execute: bool = False, timeout_seconds: int | None = None) -> DependencyScanRun:
    """Create a dependency-scan run; optionally execute local scanners.

    Execution remains opt-in and setting-gated to keep local/offline development
    deterministic. The wrapper still records manifest/tool readiness when scans
    are skipped.
    """

    root = Path(settings.BASE_DIR).resolve().parents[1]
    manifest_status = dependency_manifest_status(root=root)
    tool, command, manifest_paths = dependency_scan_command(scan_type)
    obj = DependencyScanRun.objects.create(
        scan_type=scan_type,
        status=DependencyScanRun.Status.PENDING,
        tool=tool,
        command=command,
        manifest_paths=manifest_paths,
        triggered_by=actor if getattr(actor, "is_authenticated", False) else None,
        metadata={"manifest_status": manifest_status},
    )
    execute_allowed = bool(getattr(settings, "SECURITY_DEPENDENCY_SCAN_EXECUTE_ENABLED", False))
    if not execute or not execute_allowed:
        obj.status = DependencyScanRun.Status.SKIPPED
        obj.findings = {"skipped_reason": "execution_not_requested_or_not_enabled", "execute_requested": bool(execute), "execute_enabled": execute_allowed}
        obj.completed_at = timezone.now()
        obj.save(update_fields=["status", "findings", "completed_at", "updated_at"])
        record("security.dependency_scan.skipped", actor=actor, obj=obj, after=audit_snapshot(obj))
        return obj
    if not command or not shutil.which(command[0]):
        obj.status = DependencyScanRun.Status.SKIPPED
        obj.findings = {"skipped_reason": "scanner_tool_not_available", "tool": command[0] if command else tool}
        obj.completed_at = timezone.now()
        obj.save(update_fields=["status", "findings", "completed_at", "updated_at"])
        record("security.dependency_scan.skipped", actor=actor, obj=obj, after=audit_snapshot(obj))
        return obj

    obj.status = DependencyScanRun.Status.RUNNING
    obj.started_at = timezone.now()
    obj.save(update_fields=["status", "started_at", "updated_at"])
    try:
        cwd = root / "apps/web" if scan_type == DependencyScanRun.ScanType.FRONTEND else root
        result = subprocess.run(command, cwd=cwd, check=False, capture_output=True, text=True, timeout=timeout_seconds or int(getattr(settings, "SECURITY_DEPENDENCY_SCAN_TIMEOUT_SECONDS", 120)))
        stdout = _truncate(result.stdout, 8000)
        stderr = _truncate(result.stderr, 4000)
        findings = _parse_json_or_summary(result.stdout)
        obj.exit_code = result.returncode
        obj.stdout_summary = stdout
        obj.stderr_summary = stderr
        obj.findings = findings
        obj.status = DependencyScanRun.Status.PASSED if result.returncode == 0 else DependencyScanRun.Status.WARNING
    except Exception as exc:  # noqa: BLE001 - persisted operational wrapper
        obj.status = DependencyScanRun.Status.ERROR
        obj.stderr_summary = _truncate(str(exc), 4000)
        obj.findings = {"error": str(exc)}
    obj.completed_at = timezone.now()
    obj.save(update_fields=["status", "exit_code", "stdout_summary", "stderr_summary", "findings", "completed_at", "updated_at"])
    record("security.dependency_scan.completed", actor=actor, obj=obj, after=audit_snapshot(obj))
    return obj


def dependency_scan_summary(*, limit: int = 50) -> dict[str, Any]:
    queryset = DependencyScanRun.objects.order_by("-created_at")
    latest = queryset.first()
    status_counts = dict(DependencyScanRun.objects.values_list("status").annotate(count=Count("id")))
    return {
        "manifest_status": dependency_manifest_status(),
        "summary": status_counts,
        "latest": _dependency_scan_payload(latest) if latest else None,
        "recent": [_dependency_scan_payload(item) for item in queryset[:limit]],
        "policy": {
            "execute_enabled": bool(getattr(settings, "SECURITY_DEPENDENCY_SCAN_EXECUTE_ENABLED", False)),
            "timeout_seconds": int(getattr(settings, "SECURITY_DEPENDENCY_SCAN_TIMEOUT_SECONDS", 120)),
        },
        "generated_at": timezone.now().isoformat(),
    }


def security_closeout_report(*, tenant=None) -> dict[str, Any]:
    config = configuration_security_report()
    csp = csp_report_summary(tenant=tenant, limit=25)
    dependencies = dependency_scan_summary(limit=10)
    tenant_payload = tenant_security_privacy_overview(tenant=tenant) if tenant is not None else None
    blockers = []
    warnings = []
    if config["blockers"]:
        blockers.append("Critical security configuration blockers exist.")
    if csp["new"] > int(getattr(settings, "SECURITY_CSP_NEW_REPORT_BLOCK_THRESHOLD", 50)):
        blockers.append("CSP violations exceed the configured blocker threshold.")
    elif csp["new"]:
        warnings.append("Unreviewed CSP violation reports exist.")
    latest_scan = dependencies.get("latest")
    if latest_scan is None:
        warnings.append("No dependency scan run has been recorded.")
    elif latest_scan["status"] in {DependencyScanRun.Status.FAILED, DependencyScanRun.Status.ERROR, DependencyScanRun.Status.WARNING}:
        warnings.append("Latest dependency scan is not clean.")
    if tenant_payload and tenant_payload.get("blockers"):
        blockers.extend(tenant_payload["blockers"])
    return {
        "status": "blocked" if blockers else "warning" if warnings else "ready",
        "configuration": config,
        "csp_reports": csp,
        "dependency_scans": dependencies,
        "tenant_security": tenant_payload,
        "blockers": blockers,
        "warnings": warnings,
        "generated_at": timezone.now().isoformat(),
    }


def _is_production_like_environment() -> bool:
    env = (getattr(settings, "DEPLOYMENT_ENVIRONMENT", "") or "").strip().lower()
    return env in {"production", "prod", "staging", "stage"} or bool(getattr(settings, "PRODUCTION_READINESS_STRICT", False))


def _is_https_url(value: str | None) -> bool:
    try:
        return urlparse(value or "").scheme == "https"
    except Exception:  # noqa: BLE001 - defensive URL parsing for readiness reporting
        return False


def _env_value(name: str, default: str = "") -> str:
    return (os.environ.get(name, default) or "").strip()


def _redact(value: str | None, *, keep: int = 4) -> str:
    value = value or ""
    if not value:
        return ""
    if len(value) <= keep:
        return "***"
    return f"{value[:keep]}***{value[-keep:]}"


def production_environment_checklist(*, strict: bool | None = None) -> dict[str, Any]:
    """Return an environment-focused deployment checklist.

    The function is read-only. It intentionally reports local defaults as
    warnings unless the caller opts into strict/production gating, so it remains
    safe for the user's current local-first workflow.
    """

    strict_mode = _is_production_like_environment() if strict is None else bool(strict)
    deployment_environment = getattr(settings, "DEPLOYMENT_ENVIRONMENT", "local")
    release_id = getattr(settings, "DEPLOYMENT_RELEASE_ID", "")
    secret = getattr(settings, "SECRET_KEY", "") or ""
    allowed_hosts = list(getattr(settings, "ALLOWED_HOSTS", []) or [])
    cors_origins = list(getattr(settings, "CORS_ALLOWED_ORIGINS", []) or [])
    csrf_origins = list(getattr(settings, "CSRF_TRUSTED_ORIGINS", []) or [])
    media_backend = getattr(settings, "MEDIA_STORAGE_BACKEND", "local")
    media_bucket = getattr(settings, "MEDIA_S3_BUCKET", "") or getattr(settings, "MEDIA_GCS_BUCKET", "")
    postgres_password = _env_value("POSTGRES_PASSWORD")

    condition_map = {
        "deployment_environment_declared": deployment_environment not in {"", "local", "development", "dev"},
        "release_identifier_declared": bool(release_id),
        "secret_key_not_default": "dev-insecure" not in secret and secret != "change-me" and len(secret) >= 32,
        "debug_disabled": not bool(getattr(settings, "DEBUG", False)),
        "allowed_hosts_explicit": bool(allowed_hosts) and "*" not in allowed_hosts,
        "cors_origins_https": bool(cors_origins) and all(_is_https_url(origin) for origin in cors_origins),
        "csrf_trusted_origins_configured": bool(csrf_origins) and all(_is_https_url(origin) for origin in csrf_origins),
        "frontend_base_url_https": _is_https_url(getattr(settings, "FRONTEND_BASE_URL", "")),
        "platform_base_domain_declared": bool(getattr(settings, "PLATFORM_BASE_DOMAIN", "")) and getattr(settings, "PLATFORM_BASE_DOMAIN", "") != "heiplatform.local",
        "postgres_not_local_defaults": all([
            _env_value("POSTGRES_DB") not in {"", "hei_saas"},
            _env_value("POSTGRES_USER") not in {"", "hei_saas"},
            postgres_password not in {"", "hei_saas", "password", "postgres"},
            _env_value("POSTGRES_HOST") not in {"", "localhost", "127.0.0.1", "db"},
        ]),
        "redis_url_declared": bool(_env_value("REDIS_URL")) and "localhost" not in getattr(settings, "CELERY_BROKER_URL", ""),
        "media_storage_not_local": media_backend not in {"", "local", "filesystem"},
        "media_bucket_declared": bool(media_bucket),
        "https_cookie_hsts_ready": all([
            bool(getattr(settings, "SECURE_SSL_REDIRECT", False)),
            int(getattr(settings, "SECURE_HSTS_SECONDS", 0) or 0) >= 31536000,
            bool(getattr(settings, "SESSION_COOKIE_SECURE", False)),
            bool(getattr(settings, "CSRF_COOKIE_SECURE", False)),
        ]),
        "hash_salts_separate": all([
            bool(getattr(settings, "PUBLIC_ANALYTICS_IP_HASH_SALT", "")),
            bool(getattr(settings, "PRIVACY_IDENTIFIER_HASH_SALT", "")),
            getattr(settings, "PUBLIC_ANALYTICS_IP_HASH_SALT", "") != secret,
            getattr(settings, "PRIVACY_IDENTIFIER_HASH_SALT", "") != secret,
            getattr(settings, "PUBLIC_ANALYTICS_IP_HASH_SALT", "") != getattr(settings, "PRIVACY_IDENTIFIER_HASH_SALT", ""),
        ]),
        "observability_enabled": bool(getattr(settings, "OBSERVABILITY_ENABLED", True)) and bool(getattr(settings, "OBSERVABILITY_RECORD_API_REQUESTS", True)),
        "public_analytics_enabled": bool(getattr(settings, "PUBLIC_ANALYTICS_ENABLED", True)),
        "support_impersonation_disabled": not bool(getattr(settings, "SUPPORT_IMPERSONATION_ENABLED", False)),
        "audit_retention_declared": int(getattr(settings, "AUDIT_LOG_RETENTION_DAYS", 0) or 0) >= 365,
    }
    evidence_map = {
        "deployment_environment_declared": deployment_environment,
        "release_identifier_declared": release_id or "not set",
        "secret_key_not_default": f"length={len(secret)} default={'dev-insecure' in secret}",
        "debug_disabled": f"DEBUG={bool(getattr(settings, 'DEBUG', False))}",
        "allowed_hosts_explicit": allowed_hosts,
        "cors_origins_https": cors_origins,
        "csrf_trusted_origins_configured": csrf_origins,
        "frontend_base_url_https": getattr(settings, "FRONTEND_BASE_URL", ""),
        "platform_base_domain_declared": getattr(settings, "PLATFORM_BASE_DOMAIN", ""),
        "postgres_not_local_defaults": {
            "db": _env_value("POSTGRES_DB"),
            "user": _env_value("POSTGRES_USER"),
            "host": _env_value("POSTGRES_HOST"),
            "password": _redact(postgres_password),
        },
        "redis_url_declared": "set" if _env_value("REDIS_URL") else "not set",
        "media_storage_not_local": media_backend,
        "media_bucket_declared": "set" if media_bucket else "not set",
        "https_cookie_hsts_ready": security_header_policy_payload()["https"],
        "hash_salts_separate": {
            "public_analytics_salt_set": bool(getattr(settings, "PUBLIC_ANALYTICS_IP_HASH_SALT", "")),
            "privacy_identifier_salt_set": bool(getattr(settings, "PRIVACY_IDENTIFIER_HASH_SALT", "")),
            "separate_from_secret": getattr(settings, "PUBLIC_ANALYTICS_IP_HASH_SALT", "") != secret and getattr(settings, "PRIVACY_IDENTIFIER_HASH_SALT", "") != secret,
            "separate_from_each_other": getattr(settings, "PUBLIC_ANALYTICS_IP_HASH_SALT", "") != getattr(settings, "PRIVACY_IDENTIFIER_HASH_SALT", ""),
        },
        "observability_enabled": {
            "enabled": bool(getattr(settings, "OBSERVABILITY_ENABLED", True)),
            "record_api_requests": bool(getattr(settings, "OBSERVABILITY_RECORD_API_REQUESTS", True)),
        },
        "public_analytics_enabled": bool(getattr(settings, "PUBLIC_ANALYTICS_ENABLED", True)),
        "support_impersonation_disabled": bool(getattr(settings, "SUPPORT_IMPERSONATION_ENABLED", False)),
        "audit_retention_declared": int(getattr(settings, "AUDIT_LOG_RETENTION_DAYS", 0) or 0),
    }
    items = []
    for definition in PRODUCTION_ENVIRONMENT_CHECKS:
        passing = bool(condition_map.get(definition["key"], False))
        item = {**definition, "passing": passing, "evidence": evidence_map.get(definition["key"])}
        if not passing:
            item["release_impact"] = "blocker" if strict_mode and definition["severity"] in {"critical", "high"} else "warning"
        else:
            item["release_impact"] = "passed"
        items.append(item)
    blockers = [item for item in items if item["release_impact"] == "blocker"]
    warnings = [item for item in items if item["release_impact"] == "warning"]
    return {
        "status": "blocked" if blockers else "warning" if warnings else "ready",
        "strict": strict_mode,
        "environment": deployment_environment,
        "release_id": release_id,
        "summary": {
            "total": len(items),
            "passed": sum(1 for item in items if item["passing"]),
            "blockers": len(blockers),
            "warnings": len(warnings),
        },
        "items": items,
        "blockers": blockers,
        "warnings": warnings,
        "generated_at": timezone.now().isoformat(),
    }


def production_runbook_source_status(*, root: Path | None = None) -> dict[str, Any]:
    root = root or Path(settings.BASE_DIR).resolve().parents[1]
    required_files = [
        "P10_PART4_PRODUCTION_HARDENING_CONTEXT.md",
        "docs/PRODUCTION_DEPLOYMENT_RUNBOOK.md",
        "docs/PRODUCTION_ENVIRONMENT_CHECKLIST.md",
        "infra/scripts/production_p10_final_closeout_check.sh",
        "apps/api/apps/security/management/commands/p10_production_closeout_check.py",
        "apps/api/tests/production_security/test_p10_part4_production_hardening.py",
    ]
    required_commands = [
        "p8_launch_closeout_check",
        "p9_observability_check",
        "p10_billing_check",
        "p10_security_privacy_check",
        "p10_security_closeout_check",
        "p10_production_closeout_check",
    ]
    files = [{"path": item, "exists": (root / item).exists()} for item in required_files]
    command_files = [
        {
            "command": command,
            "path": f"apps/api/apps/{'website_config' if command.startswith('p8_') else 'observability' if command.startswith('p9_') else 'payments' if command == 'p10_billing_check' else 'security'}/management/commands/{command}.py",
        }
        for command in required_commands
    ]
    commands = [{**item, "exists": (root / item["path"]).exists()} for item in command_files]
    missing = [item["path"] for item in files if not item["exists"]] + [item["path"] for item in commands if not item["exists"]]
    return {
        "ready": not missing,
        "files": files,
        "commands": commands,
        "missing": missing,
    }


def production_hardening_closeout_report(*, tenant=None, strict: bool | None = None, include_launch: bool = True) -> dict[str, Any]:
    """Aggregate final production-readiness gates across P8-P10 surfaces."""

    source = production_runbook_source_status()
    environment = production_environment_checklist(strict=strict)
    security = security_closeout_report(tenant=tenant)
    billing = None
    observability = None
    launch = None

    try:
        from apps.payments.services import platform_billing_overview

        billing = platform_billing_overview(limit=100)
    except Exception as exc:  # noqa: BLE001 - closeout should report unavailable optional modules
        billing = {"status": "unavailable", "error": str(exc)}

    try:
        from apps.observability.services import platform_tenant_health_overview

        observability = platform_tenant_health_overview(limit=100)
    except Exception as exc:  # noqa: BLE001
        observability = {"status": "unavailable", "error": str(exc)}

    if include_launch:
        try:
            from apps.website_config.launch_closeout import p8_launch_closeout_payload

            launch = p8_launch_closeout_payload(tenant=tenant, include_tenants=tenant is None)
        except Exception as exc:  # noqa: BLE001
            launch = {"status": "unavailable", "error": str(exc)}

    blockers: list[str] = []
    warnings: list[str] = []
    if not source["ready"]:
        blockers.append("Production runbook/source closeout files are missing.")
    if environment["blockers"]:
        blockers.append("Production environment checklist has blockers.")
    if environment["warnings"]:
        warnings.append("Production environment checklist has warnings.")
    if security.get("blockers"):
        blockers.append("P10 security closeout has blockers.")
    if security.get("warnings"):
        warnings.append("P10 security closeout has warnings.")
    if isinstance(launch, dict) and launch.get("status") == "blocked":
        blockers.append("P8 launch closeout has blockers.")
    elif isinstance(launch, dict) and launch.get("status") in {"warning", "unavailable"}:
        warnings.append("P8 launch closeout is warning or unavailable.")
    if isinstance(observability, dict) and observability.get("status") in {"blocked", "unavailable"}:
        warnings.append("P9 observability closeout is blocked or unavailable.")
    if isinstance(billing, dict) and billing.get("status") == "unavailable":
        warnings.append("P10 billing overview is unavailable.")

    return {
        "part": "P10 Part 4",
        "status": "blocked" if blockers else "warning" if warnings else "ready",
        "source": source,
        "environment": environment,
        "security": security,
        "launch": launch,
        "observability": observability,
        "billing": billing,
        "blockers": blockers,
        "warnings": warnings,
        "generated_at": timezone.now().isoformat(),
    }


def _positive_int_or_none(value: Any) -> int | None:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed >= 0 else None


def _parse_json_or_summary(value: str) -> dict[str, Any]:
    try:
        parsed = json.loads(value or "{}")
        return parsed if isinstance(parsed, dict) else {"results": parsed}
    except json.JSONDecodeError:
        return {"summary": _truncate(value, 2000)}


def _csp_report_payload(item: CspViolationReport) -> dict[str, Any]:
    return {
        "id": str(item.id),
        "tenant_id": str(item.tenant_id) if item.tenant_id else None,
        "status": item.status,
        "disposition": item.disposition,
        "effective_directive": item.effective_directive,
        "violated_directive": item.violated_directive,
        "blocked_uri": item.blocked_uri,
        "document_uri": item.document_uri,
        "source_file": item.source_file,
        "line_number": item.line_number,
        "column_number": item.column_number,
        "sample": item.sample,
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
    }


def _dependency_scan_payload(item: DependencyScanRun | None) -> dict[str, Any] | None:
    if item is None:
        return None
    return {
        "id": str(item.id),
        "scan_type": item.scan_type,
        "status": item.status,
        "tool": item.tool,
        "command": item.command,
        "manifest_paths": item.manifest_paths,
        "findings": item.findings,
        "stdout_summary": item.stdout_summary,
        "stderr_summary": item.stderr_summary,
        "exit_code": item.exit_code,
        "started_at": item.started_at.isoformat() if item.started_at else None,
        "completed_at": item.completed_at.isoformat() if item.completed_at else None,
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
    }
