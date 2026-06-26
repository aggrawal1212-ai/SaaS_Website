from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from django.db.models import QuerySet
from django.utils import timezone

from apps.academics.models import MasterDataImportBatch
from apps.audit.services import record as audit_record


@dataclass(frozen=True)
class ImportBatchCleanupPolicy:
    older_than_days: int = 30
    mode: str = MasterDataImportBatch.Mode.PREVIEW
    status: str = "all"
    tenant_slug: str = ""
    include_committed: bool = False

    @property
    def cutoff(self):
        days = max(0, int(self.older_than_days))
        return timezone.now() - timedelta(days=days)


def cleanup_queryset(policy: ImportBatchCleanupPolicy) -> QuerySet[MasterDataImportBatch]:
    """Return the import batches selected by the retention policy.

    The default policy is intentionally conservative: it only selects preview /
    dry-run batches older than the configured age. Committed imports are never
    selected unless include_committed=True and mode explicitly allows import/all.
    """
    queryset = MasterDataImportBatch.objects.select_related("tenant", "actor").filter(created_at__lt=policy.cutoff)

    if policy.tenant_slug:
        queryset = queryset.filter(tenant__slug=policy.tenant_slug)

    mode = (policy.mode or MasterDataImportBatch.Mode.PREVIEW).lower()
    if mode in {MasterDataImportBatch.Mode.PREVIEW, MasterDataImportBatch.Mode.IMPORT}:
        queryset = queryset.filter(mode=mode)
    elif mode != "all":
        queryset = queryset.none()

    status = (policy.status or "all").lower()
    if status in {MasterDataImportBatch.Status.COMPLETED, MasterDataImportBatch.Status.FAILED}:
        queryset = queryset.filter(status=status)
    elif status != "all":
        queryset = queryset.none()

    if not policy.include_committed:
        queryset = queryset.filter(mode=MasterDataImportBatch.Mode.PREVIEW, dry_run=True)

    return queryset.order_by("tenant__slug", "created_at")


def cleanup_preview_import_batches(policy: ImportBatchCleanupPolicy, *, execute: bool = False, actor=None) -> dict[str, Any]:
    queryset = cleanup_queryset(policy)
    selected = list(queryset)
    by_tenant: dict[str, int] = {}
    batches: list[dict[str, Any]] = []
    for batch in selected:
        tenant_slug = getattr(batch.tenant, "slug", "") or "unknown"
        by_tenant[tenant_slug] = by_tenant.get(tenant_slug, 0) + 1
        batches.append(
            {
                "id": str(batch.id),
                "tenant_slug": tenant_slug,
                "mode": batch.mode,
                "status": batch.status,
                "dry_run": batch.dry_run,
                "source_format": batch.source_format,
                "original_filename": batch.original_filename,
                "created_at": batch.created_at.isoformat(),
            }
        )

    payload: dict[str, Any] = {
        "status": "deleted" if execute else "dry_run",
        "selected_count": len(selected),
        "deleted_count": 0,
        "cutoff": policy.cutoff.isoformat(),
        "policy": {
            "older_than_days": policy.older_than_days,
            "mode": policy.mode,
            "status": policy.status,
            "tenant_slug": policy.tenant_slug,
            "include_committed": policy.include_committed,
            "default_safety": "Committed imports are preserved unless include_committed is true; preview cleanup is the default.",
        },
        "by_tenant": by_tenant,
        "batches": batches,
    }

    if execute and selected:
        ids = [batch.id for batch in selected]
        deleted_count, _details = MasterDataImportBatch.objects.filter(id__in=ids).delete()
        payload["deleted_count"] = deleted_count
        audit_record(
            "master_data.import_batch_cleanup",
            actor=actor,
            after={key: value for key, value in payload.items() if key != "batches"} | {"batch_ids": [str(item) for item in ids]},
        )

    return payload


def delete_preview_import_batch(tenant, batch: MasterDataImportBatch, *, actor=None) -> dict[str, Any]:
    """Delete one tenant-owned preview batch, refusing committed imports."""
    if batch.tenant_id != tenant.id:
        raise ValueError("Import batch does not belong to the current institution.")
    if batch.mode != MasterDataImportBatch.Mode.PREVIEW or not batch.dry_run:
        raise ValueError("Only preview / dry-run import batches can be deleted from the import history.")

    payload = {
        "status": "deleted",
        "import_batch_id": str(batch.id),
        "mode": batch.mode,
        "dry_run": batch.dry_run,
        "original_filename": batch.original_filename,
    }
    audit_record("master_data.import_batch_deleted", tenant=tenant, actor=actor, obj=batch, before=payload)
    batch.delete()
    return payload
