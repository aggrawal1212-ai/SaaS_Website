"""Tenant media quota inspection and enforcement helpers."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from django.conf import settings
from django.db.models import Count, Sum
from rest_framework.exceptions import ValidationError

from .models import DocumentLifecycleEvent, FileAsset, TenantMediaQuota
from .services import create_lifecycle_event


@dataclass(frozen=True)
class UploadQuotaIntent:
    size_bytes: int
    visibility: str
    category=None
    replacing_asset: FileAsset | None = None


def tenant_media_quota_payload(*, tenant) -> dict[str, Any]:
    policy = effective_quota_policy(tenant)
    usage = current_media_usage(tenant)
    thresholds = _thresholds(policy, usage)
    return {
        "tenant": tenant.slug,
        "policy": policy,
        "usage": usage,
        "thresholds": thresholds,
        "status": "blocked" if thresholds["blocked"] else "warning" if thresholds["warning"] else "ok",
    }


def effective_quota_policy(tenant) -> dict[str, Any]:
    row = TenantMediaQuota.objects.filter(tenant=tenant).first()
    category_limits = dict(getattr(row, "max_bytes_by_category", {}) or {}) if row else {}
    return {
        "source": "tenant" if row else "settings",
        "is_enforced": bool(row.is_enforced) if row else True,
        "max_storage_bytes": int(row.max_storage_bytes if row else getattr(settings, "MEDIA_TENANT_STORAGE_QUOTA_BYTES", 0) or 0),
        "max_file_count": int(row.max_file_count if row else getattr(settings, "MEDIA_TENANT_FILE_QUOTA_COUNT", 0) or 0),
        "max_public_storage_bytes": int(row.max_public_storage_bytes if row else getattr(settings, "MEDIA_TENANT_PUBLIC_QUOTA_BYTES", 0) or 0),
        "max_private_storage_bytes": int(row.max_private_storage_bytes if row else getattr(settings, "MEDIA_TENANT_PRIVATE_QUOTA_BYTES", 0) or 0),
        "max_bytes_by_category": category_limits,
        "warning_threshold_percent": int(row.warning_threshold_percent if row else getattr(settings, "MEDIA_QUOTA_WARNING_THRESHOLD_PERCENT", 80) or 80),
    }


def current_media_usage(tenant) -> dict[str, Any]:
    qs = FileAsset.objects.filter(tenant=tenant, physical_deleted_at__isnull=True).exclude(
        lifecycle_status=FileAsset.LifecycleStatus.REPLACED
    )
    total_bytes = qs.aggregate(total=Sum("size_bytes"))["total"] or 0
    public_bytes = qs.filter(visibility=FileAsset.Visibility.PUBLIC).aggregate(total=Sum("size_bytes"))["total"] or 0
    private_bytes = qs.exclude(visibility=FileAsset.Visibility.PUBLIC).aggregate(total=Sum("size_bytes"))["total"] or 0
    by_category = []
    for row in (
        qs.values("category_id", "category__key", "category__name")
        .annotate(count=Count("id"), bytes=Sum("size_bytes"))
        .order_by("category__sequence", "category__name")
    ):
        by_category.append({
            "category_id": str(row["category_id"]) if row["category_id"] else None,
            "category_key": row["category__key"],
            "category_name": row["category__name"] or "Uncategorised",
            "file_count": row["count"],
            "size_bytes": int(row["bytes"] or 0),
        })
    return {
        "file_count": qs.count(),
        "total_size_bytes": int(total_bytes),
        "public_size_bytes": int(public_bytes),
        "private_size_bytes": int(private_bytes),
        "by_category": by_category,
    }


def check_upload_quota(*, tenant, size_bytes: int, visibility: str, category=None, replacing_asset: FileAsset | None = None, actor=None) -> dict[str, Any]:
    payload = tenant_media_quota_payload(tenant=tenant)
    policy = payload["policy"]
    usage = payload["usage"]
    delta = max(0, int(size_bytes or 0) - int(getattr(replacing_asset, "size_bytes", 0) or 0))
    file_delta = 0 if replacing_asset is not None else 1
    projections = {
        "file_count": usage["file_count"] + file_delta,
        "total_size_bytes": usage["total_size_bytes"] + delta,
        "public_size_bytes": usage["public_size_bytes"] + (delta if visibility == FileAsset.Visibility.PUBLIC else 0),
        "private_size_bytes": usage["private_size_bytes"] + (delta if visibility != FileAsset.Visibility.PUBLIC else 0),
    }
    blockers = []
    _check_limit(blockers, "total_storage", projections["total_size_bytes"], policy["max_storage_bytes"])
    _check_limit(blockers, "file_count", projections["file_count"], policy["max_file_count"])
    _check_limit(blockers, "public_storage", projections["public_size_bytes"], policy["max_public_storage_bytes"])
    _check_limit(blockers, "private_storage", projections["private_size_bytes"], policy["max_private_storage_bytes"])

    category_key = getattr(category, "key", None)
    if category_key:
        current = next((item["size_bytes"] for item in usage["by_category"] if item.get("category_key") == category_key), 0)
        limit = _category_limit(policy, category)
        _check_limit(blockers, f"category:{category_key}", int(current) + delta, limit)

    result = {**payload, "intent": {"size_bytes": int(size_bytes or 0), "delta_bytes": delta, "visibility": visibility, "category_key": category_key}, "projections": projections, "blockers": blockers}
    if blockers:
        try:
            from .billing import record_media_billing_event
            from .models import MediaBillingEvent

            record_media_billing_event(
                tenant=tenant,
                asset=replacing_asset,
                event_type=MediaBillingEvent.EventType.QUOTA_BLOCKED,
                quantity=int(size_bytes or 0),
                unit="bytes",
                metadata={"blockers": blockers, "intent": result.get("intent")},
            )
        except Exception:
            pass
    if blockers and policy.get("is_enforced"):
        asset = replacing_asset or FileAsset(tenant=tenant, original_filename="quota-check", size_bytes=size_bytes or 0, visibility=visibility)
        if getattr(asset, "pk", None):
            create_lifecycle_event(
                asset,
                DocumentLifecycleEvent.EventType.QUOTA_BLOCKED,
                actor=actor,
                after={"blockers": blockers, "quota": result},
                note="Media upload blocked by tenant quota policy.",
            )
        raise ValidationError({"detail": "This upload would exceed the tenant media quota.", "quota": result})
    if payload.get("status") == "warning":
        try:
            from .billing import record_media_billing_event
            from .models import MediaBillingEvent

            record_media_billing_event(
                tenant=tenant,
                asset=replacing_asset,
                event_type=MediaBillingEvent.EventType.QUOTA_WARNING,
                quantity=int(size_bytes or 0),
                unit="bytes",
                metadata={"intent": result.get("intent"), "thresholds": payload.get("thresholds")},
            )
        except Exception:
            pass
    return result


def _thresholds(policy: dict[str, Any], usage: dict[str, Any]) -> dict[str, Any]:
    warning_percent = max(1, int(policy.get("warning_threshold_percent") or 80))
    limits = {
        "total_storage": (usage["total_size_bytes"], policy.get("max_storage_bytes") or 0),
        "file_count": (usage["file_count"], policy.get("max_file_count") or 0),
        "public_storage": (usage["public_size_bytes"], policy.get("max_public_storage_bytes") or 0),
        "private_storage": (usage["private_size_bytes"], policy.get("max_private_storage_bytes") or 0),
    }
    rows = []
    blocked = False
    warning = False
    for key, (used, limit) in limits.items():
        limit = int(limit or 0)
        percent = None if not limit else round((int(used or 0) / limit) * 100, 2)
        state = "disabled" if not limit else "blocked" if int(used or 0) > limit else "warning" if percent is not None and percent >= warning_percent else "ok"
        blocked = blocked or state == "blocked"
        warning = warning or state == "warning"
        rows.append({"key": key, "used": int(used or 0), "limit": limit, "percent": percent, "state": state})
    return {"blocked": blocked, "warning": warning, "checks": rows}


def _check_limit(blockers: list[dict[str, Any]], key: str, used: int, limit: int) -> None:
    limit = int(limit or 0)
    if limit and int(used or 0) > limit:
        blockers.append({"key": key, "used": int(used or 0), "limit": limit, "over_by": int(used or 0) - limit})


def _category_limit(policy: dict[str, Any], category) -> int:
    limits = policy.get("max_bytes_by_category") or {}
    if not isinstance(limits, dict) or category is None:
        return 0
    for key in (str(getattr(category, "id", "")), getattr(category, "key", ""), getattr(category, "name", "")):
        if key and key in limits:
            try:
                return int(limits[key] or 0)
            except (TypeError, ValueError):
                return 0
    return 0
