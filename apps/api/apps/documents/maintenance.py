"""Bulk media maintenance helpers for production operations."""
from __future__ import annotations

from typing import Any

from django.core.files.storage import default_storage
from django.db.models import Sum
from django.utils import timezone

from .derivatives import cleanup_asset_derivatives, generate_asset_derivatives, queue_asset_derivatives
from .image_processing import finalize_asset_image_metadata
from .models import CDNInvalidationRequest, DocumentLifecycleEvent, FileAsset
from .services import create_lifecycle_event

DERIVATIVE_MARKERS = ("__thumbnail-", "__responsive-")


def asset_derivative_status(asset: FileAsset) -> dict[str, Any]:
    metadata = asset.metadata if isinstance(asset.metadata, dict) else {}
    responsive = metadata.get("responsive") if isinstance(metadata.get("responsive"), dict) else {}
    variants = [variant for variant in responsive.get("variants") or [] if isinstance(variant, dict)]
    status_counts: dict[str, int] = {}
    size_bytes = 0
    missing_generated = 0
    for variant in variants:
        status = str(variant.get("status") or "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1
        size_bytes += int(variant.get("size_bytes") or 0)
        path = variant.get("storage_path")
        if status == "generated" and path and not default_storage.exists(path):
            missing_generated += 1
    return {
        "variant_count": len(variants),
        "status": responsive.get("status") or "none",
        "status_counts": status_counts,
        "generated_count": status_counts.get("generated", 0),
        "queued_count": status_counts.get("queued", 0),
        "planned_count": status_counts.get("planned", 0),
        "failed_count": status_counts.get("failed", 0) + status_counts.get("blocked", 0) + status_counts.get("missing", 0),
        "missing_generated_count": missing_generated,
        "total_size_bytes": size_bytes,
        "last_generated_at": responsive.get("last_generated_at"),
    }


def media_maintenance_payload(*, tenant=None) -> dict[str, Any]:
    queryset = FileAsset.objects.all()
    if tenant is not None:
        queryset = queryset.filter(tenant=tenant)
    total_size = queryset.aggregate(total=Sum("size_bytes"))["total"] or 0
    image_queryset = queryset.filter(mime_type__startswith="image/")
    derivative_summary = _aggregate_derivatives(image_queryset)
    return {
        "tenant": getattr(tenant, "slug", None),
        "generated_at": timezone.now().isoformat(),
        "assets": {
            "total": queryset.count(),
            "images": image_queryset.count(),
            "public": queryset.filter(visibility=FileAsset.Visibility.PUBLIC).count(),
            "private": queryset.filter(visibility=FileAsset.Visibility.TENANT_PRIVATE).count(),
            "restricted": queryset.filter(visibility=FileAsset.Visibility.RESTRICTED).count(),
            "archived": queryset.filter(lifecycle_status=FileAsset.LifecycleStatus.ARCHIVED).count(),
            "review_due": queryset.filter(lifecycle_status=FileAsset.LifecycleStatus.REVIEW_DUE).count(),
            "expired": queryset.filter(lifecycle_status=FileAsset.LifecycleStatus.EXPIRED).count(),
            "archived_physical_pending_delete": queryset.filter(lifecycle_status=FileAsset.LifecycleStatus.ARCHIVED, physical_deleted_at__isnull=True).count(),
            "archived_physical_deleted": queryset.filter(physical_deleted_at__isnull=False).count(),
            "total_size_bytes": int(total_size),
            "public_downloads": sum(asset.public_download_count or 0 for asset in queryset.only("public_download_count")),
        },
        "derivatives": derivative_summary,
        "storage": detect_storage_issues(tenant=tenant, limit=50),
        "storage_provider": _storage_provider_health(),
        "quota": _quota_payload(tenant),
        "cdn_invalidation": _cdn_payload(tenant),
    }


def detect_storage_issues(*, tenant=None, limit: int = 100) -> dict[str, Any]:
    queryset = FileAsset.objects.all()
    if tenant is not None:
        queryset = queryset.filter(tenant=tenant)
    missing_sources = []
    missing_derivatives = []
    for asset in queryset.iterator():
        if asset.storage_backend == FileAsset.StorageBackend.LOCAL and asset.storage_path and not default_storage.exists(asset.storage_path):
            if len(missing_sources) < limit:
                missing_sources.append(_issue_asset(asset, "source_missing", asset.storage_path))
        status = asset_derivative_status(asset)
        if status["missing_generated_count"]:
            if len(missing_derivatives) < limit:
                missing_derivatives.append(_issue_asset(asset, "generated_derivative_missing", str(status["missing_generated_count"])))
    return {
        "missing_source_count": len(missing_sources),
        "missing_generated_derivative_count": len(missing_derivatives),
        "missing_sources": missing_sources,
        "missing_derivatives": missing_derivatives,
        "orphan_derivatives": detect_orphan_derivative_files(tenant=tenant, limit=limit),
    }


def detect_orphan_derivative_files(*, tenant=None, limit: int = 100) -> dict[str, Any]:
    referenced = _referenced_derivative_paths(tenant=tenant)
    scanned = []
    prefixes = _tenant_storage_prefixes(tenant)
    for prefix in prefixes:
        scanned.extend(_walk_storage_files(prefix, max_items=limit * 5))
    candidates = [path for path in scanned if any(marker in path for marker in DERIVATIVE_MARKERS)]
    orphans = [path for path in candidates if path not in referenced]
    return {"count": len(orphans), "samples": orphans[:limit]}


def repair_asset_metadata(asset: FileAsset, *, actor=None, save: bool = True) -> dict[str, Any]:
    before = asset.metadata if isinstance(asset.metadata, dict) else {}
    changed = False
    if (asset.mime_type or "").lower().startswith("image/"):
        changed = finalize_asset_image_metadata(asset)
    after = asset.metadata if isinstance(asset.metadata, dict) else {}
    result = {"changed": changed, "asset_id": str(asset.id), "responsive_status": (after.get("responsive") or {}).get("status") if isinstance(after.get("responsive"), dict) else None}
    if changed and save:
        asset.save(update_fields=["metadata", "updated_at"])
        create_lifecycle_event(
            asset,
            DocumentLifecycleEvent.EventType.METADATA_REPAIRED,
            actor=actor,
            before={"metadata": before},
            after={"metadata": after, "result": result},
            note="Media metadata repaired from storage path and image policy.",
        )
    return result


def repair_media_library(*, tenant=None, actor=None, fix: bool = False) -> dict[str, int]:
    queryset = FileAsset.objects.all()
    if tenant is not None:
        queryset = queryset.filter(tenant=tenant)
    checked = 0
    changed = 0
    for asset in queryset.iterator():
        checked += 1
        result = repair_asset_metadata(asset, actor=actor, save=fix)
        changed += int(bool(result.get("changed")))
    return {"checked": checked, "changed": changed, "fixed": changed if fix else 0}


def run_media_maintenance_action(action: str, *, tenant=None, actor=None, force: bool = False, fix: bool = False) -> dict[str, Any]:
    if action == "queue_derivatives":
        count = 0
        queryset = _image_queryset(tenant)
        for asset in queryset.iterator():
            count += int(queue_asset_derivatives(asset, actor=actor, force=force).get("variant_count") or 0)
        return {"action": action, "queued_variants": count}
    if action == "generate_derivatives":
        generated = 0
        assets = 0
        for asset in _image_queryset(tenant).iterator():
            result = generate_asset_derivatives(asset, actor=actor, force=force)
            assets += 1
            generated += int(result.get("generated_count") or 0)
        return {"action": action, "asset_count": assets, "generated_variants": generated}
    if action == "repair_metadata":
        return {"action": action, **repair_media_library(tenant=tenant, actor=actor, fix=fix)}
    if action == "inspect_storage":
        return {"action": action, **detect_storage_issues(tenant=tenant)}
    raise ValueError("Unsupported media maintenance action.")


def _storage_provider_health() -> dict[str, Any]:
    try:
        from .storage_health import media_storage_health_payload

        return media_storage_health_payload()
    except Exception as exc:  # pragma: no cover - defensive dashboard payload
        return {"status": "unavailable", "error": str(exc)[:160]}


def _aggregate_derivatives(queryset) -> dict[str, Any]:
    aggregate = {
        "variant_count": 0,
        "generated_count": 0,
        "queued_count": 0,
        "planned_count": 0,
        "failed_count": 0,
        "missing_generated_count": 0,
        "total_size_bytes": 0,
        "assets_needing_generation": 0,
    }
    for asset in queryset.iterator():
        status = asset_derivative_status(asset)
        aggregate["variant_count"] += status["variant_count"]
        aggregate["generated_count"] += status["generated_count"]
        aggregate["queued_count"] += status["queued_count"]
        aggregate["planned_count"] += status["planned_count"]
        aggregate["failed_count"] += status["failed_count"]
        aggregate["missing_generated_count"] += status["missing_generated_count"]
        aggregate["total_size_bytes"] += status["total_size_bytes"]
        if status["queued_count"] or status["planned_count"] or status["failed_count"] or status["missing_generated_count"]:
            aggregate["assets_needing_generation"] += 1
    return aggregate


def _image_queryset(tenant):
    queryset = FileAsset.objects.exclude(lifecycle_status__in=[FileAsset.LifecycleStatus.ARCHIVED, FileAsset.LifecycleStatus.REPLACED]).filter(mime_type__startswith="image/")
    if tenant is not None:
        queryset = queryset.filter(tenant=tenant)
    return queryset


def _referenced_derivative_paths(*, tenant=None) -> set[str]:
    queryset = FileAsset.objects.all()
    if tenant is not None:
        queryset = queryset.filter(tenant=tenant)
    paths: set[str] = set()
    for asset in queryset.iterator():
        metadata = asset.metadata if isinstance(asset.metadata, dict) else {}
        responsive = metadata.get("responsive") if isinstance(metadata.get("responsive"), dict) else {}
        for variant in responsive.get("variants") or []:
            if isinstance(variant, dict) and variant.get("storage_path"):
                paths.add(variant["storage_path"])
    return paths


def _tenant_storage_prefixes(tenant) -> list[str]:
    if tenant is None:
        return ["tenants", "platform"]
    return [f"tenants/{tenant.id}/public", f"tenants/{tenant.id}/private"]


def _walk_storage_files(prefix: str, *, max_items: int) -> list[str]:
    found: list[str] = []

    def walk(path: str):
        if len(found) >= max_items:
            return
        try:
            dirs, files = default_storage.listdir(path)
        except Exception:
            return
        for name in files:
            if len(found) >= max_items:
                return
            found.append(f"{path.rstrip('/')}/{name}")
        for directory in dirs:
            walk(f"{path.rstrip('/')}/{directory}")

    walk(prefix)
    return found


def _issue_asset(asset: FileAsset, issue: str, path: str) -> dict[str, str]:
    return {
        "asset_id": str(asset.id),
        "original_filename": asset.original_filename,
        "issue": issue,
        "path": path,
    }


def _quota_payload(tenant):
    if tenant is None:
        return None
    try:
        from .quotas import tenant_media_quota_payload

        return tenant_media_quota_payload(tenant=tenant)
    except Exception as exc:  # pragma: no cover - defensive dashboard payload
        return {"status": "unavailable", "error": str(exc)[:160]}


def _cdn_payload(tenant):
    try:
        from .cdn import cdn_invalidation_policy_payload

        queryset = CDNInvalidationRequest.objects.all()
        if tenant is not None:
            queryset = queryset.filter(tenant=tenant)
        return {
            "policy": cdn_invalidation_policy_payload(),
            "pending": queryset.filter(status=CDNInvalidationRequest.Status.PENDING).count(),
            "failed": queryset.filter(status=CDNInvalidationRequest.Status.FAILED).count(),
            "sent": queryset.filter(status=CDNInvalidationRequest.Status.SENT).count(),
        }
    except Exception as exc:  # pragma: no cover - defensive dashboard payload
        return {"status": "unavailable", "error": str(exc)[:160]}
