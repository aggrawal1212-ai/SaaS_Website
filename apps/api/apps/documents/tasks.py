"""Scheduled document lifecycle helpers.

These functions are intentionally framework-light so they can be called by a
management command, Celery beat, cron, or a local smoke test. P7 keeps the
policy close to the FileAsset model instead of scattering review/expiry checks
through public views.
"""
from __future__ import annotations

from .lifecycle import asset_snapshot, refresh_asset_lifecycle_status
from .models import DocumentLifecycleEvent, FileAsset
from .services import create_lifecycle_event


def flag_due_document_lifecycle(*, tenant=None) -> int:
    """Mark active documents as review_due/expired when dates require it."""
    queryset = FileAsset.objects.select_related("tenant", "document_owner").exclude(
        lifecycle_status__in=[FileAsset.LifecycleStatus.ARCHIVED, FileAsset.LifecycleStatus.REPLACED]
    )
    if tenant is not None:
        queryset = queryset.filter(tenant=tenant)

    changed_count = 0
    for asset in queryset.iterator():
        before = asset_snapshot(asset)
        old_status = asset.lifecycle_status
        if not refresh_asset_lifecycle_status(asset, save=True):
            continue
        changed_count += 1
        event_type = (
            DocumentLifecycleEvent.EventType.EXPIRED
            if asset.lifecycle_status == FileAsset.LifecycleStatus.EXPIRED
            else DocumentLifecycleEvent.EventType.REVIEW_DUE
        )
        create_lifecycle_event(
            asset,
            event_type,
            before=before,
            after=asset_snapshot(asset),
            note=f"Lifecycle status changed from {old_status} to {asset.lifecycle_status}.",
        )
    return changed_count

# P7 Part 07 Celery/beat task wrappers. The underlying functions remain plain
# Python so local commands and tests can use the same behaviour without a broker.
try:  # pragma: no cover - import availability depends on installed extras
    from celery import shared_task
except Exception:  # pragma: no cover
    shared_task = None


def process_media_jobs_scheduled(*, tenant_slug: str | None = None, limit: int | None = None) -> dict:
    from apps.tenants.models import Tenant
    from .jobs import process_queued_media_jobs

    if tenant_slug:
        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            return {"processed": 0, "succeeded": 0, "failed": 0, "error": "tenant_not_found"}
        return process_queued_media_jobs(tenant=tenant, limit=limit)
    aggregate = {"processed": 0, "succeeded": 0, "failed": 0, "tenants": {}}
    for tenant in Tenant.objects.filter(status=Tenant.Status.ACTIVE).iterator():
        result = process_queued_media_jobs(tenant=tenant, limit=limit)
        aggregate["tenants"][tenant.slug] = result
        aggregate["processed"] += int(result.get("processed") or 0)
        aggregate["succeeded"] += int(result.get("succeeded") or 0)
        aggregate["failed"] += int(result.get("failed") or 0)
    return aggregate


def flag_due_documents_scheduled(*, tenant_slug: str | None = None) -> dict:
    from apps.tenants.models import Tenant

    if tenant_slug:
        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            return {"changed": 0, "error": "tenant_not_found"}
        return {"changed": flag_due_document_lifecycle(tenant=tenant), "tenants": {tenant.slug: None}}
    changed = 0
    per_tenant = {}
    for tenant in Tenant.objects.filter(status=Tenant.Status.ACTIVE).iterator():
        count = flag_due_document_lifecycle(tenant=tenant)
        per_tenant[tenant.slug] = count
        changed += count
    return {"changed": changed, "tenants": per_tenant}


def purge_archived_media_scheduled(*, tenant_slug: str | None = None, force: bool = False, limit: int | None = None) -> dict:
    from apps.tenants.models import Tenant
    from .services import purge_archived_asset_files

    if tenant_slug:
        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            return {"checked": 0, "purged": 0, "skipped": 0, "error": "tenant_not_found"}
        return purge_archived_asset_files(tenant=tenant, force=force, limit=limit)
    aggregate = {"checked": 0, "purged": 0, "skipped": 0, "tenants": {}}
    for tenant in Tenant.objects.filter(status=Tenant.Status.ACTIVE).iterator():
        result = purge_archived_asset_files(tenant=tenant, force=force, limit=limit)
        aggregate["tenants"][tenant.slug] = result
        aggregate["checked"] += int(result.get("checked") or 0)
        aggregate["purged"] += int(result.get("purged") or 0)
        aggregate["skipped"] += int(result.get("skipped") or 0)
    return aggregate


def queue_due_document_derivatives_scheduled(*, tenant_slug: str | None = None, limit: int | None = None) -> dict:
    from apps.tenants.models import Tenant
    from .jobs import enqueue_media_job
    from .models import FileAsset, MediaJob

    def queue_for_tenant(tenant):
        queryset = FileAsset.objects.filter(tenant=tenant, mime_type__startswith="image/").exclude(
            lifecycle_status__in=[FileAsset.LifecycleStatus.ARCHIVED, FileAsset.LifecycleStatus.REPLACED]
        )
        if limit:
            queryset = queryset[: int(limit)]
        count = 0
        for asset in queryset.iterator():
            metadata = asset.metadata if isinstance(asset.metadata, dict) else {}
            responsive = metadata.get("responsive") if isinstance(metadata.get("responsive"), dict) else {}
            status = responsive.get("status") or "none"
            if status in {"generated", "blocked"}:
                continue
            enqueue_media_job(
                job_type=MediaJob.JobType.DERIVATIVE_GENERATE,
                asset=asset,
                tenant=tenant,
                payload={"force": False, "queue_first": True, "source": "scheduled_derivative_queue"},
                priority=60,
            )
            count += 1
        return count

    if tenant_slug:
        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            return {"queued": 0, "error": "tenant_not_found"}
        return {"queued": queue_for_tenant(tenant), "tenants": {tenant.slug: None}}
    queued = 0
    per_tenant = {}
    for tenant in Tenant.objects.filter(status=Tenant.Status.ACTIVE).iterator():
        count = queue_for_tenant(tenant)
        per_tenant[tenant.slug] = count
        queued += count
    return {"queued": queued, "tenants": per_tenant}


def process_cdn_invalidations_scheduled(*, tenant_slug: str | None = None, limit: int | None = None) -> dict:
    from apps.tenants.models import Tenant
    from .cdn import process_cdn_invalidation_requests

    if tenant_slug:
        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            return {"checked": 0, "sent": 0, "unsupported": 0, "failed": 0, "error": "tenant_not_found"}
        return process_cdn_invalidation_requests(tenant=tenant, limit=limit)
    aggregate = {"checked": 0, "sent": 0, "unsupported": 0, "failed": 0, "dry_run": 0, "tenants": {}}
    for tenant in Tenant.objects.filter(status=Tenant.Status.ACTIVE).iterator():
        result = process_cdn_invalidation_requests(tenant=tenant, limit=limit)
        aggregate["tenants"][tenant.slug] = result
        for key in ["checked", "sent", "unsupported", "failed", "dry_run"]:
            aggregate[key] += int(result.get(key) or 0)
    return aggregate


def emit_media_billing_events_scheduled(*, tenant_slug: str | None = None, limit: int | None = None, snapshot: bool = True) -> dict:
    from apps.tenants.models import Tenant
    from .billing import create_storage_snapshot_events, emit_media_billing_events

    if tenant_slug:
        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            return {"checked": 0, "sent": 0, "skipped": 0, "failed": 0, "error": "tenant_not_found"}
        result = {}
        if snapshot:
            result["snapshot"] = create_storage_snapshot_events(tenant=tenant)
        result["emit"] = emit_media_billing_events(tenant=tenant, limit=limit)
        return result
    aggregate = {"tenants": {}}
    for tenant in Tenant.objects.filter(status=Tenant.Status.ACTIVE).iterator():
        result = {}
        if snapshot:
            result["snapshot"] = create_storage_snapshot_events(tenant=tenant)
        result["emit"] = emit_media_billing_events(tenant=tenant, limit=limit)
        aggregate["tenants"][tenant.slug] = result
    return aggregate


def send_document_review_reminders_scheduled(*, tenant_slug: str | None = None, window_days: int | None = None, dry_run: bool = False) -> dict:
    from apps.tenants.models import Tenant
    from .review_reminders import send_document_review_reminders

    if tenant_slug:
        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            return {"scanned_assets": 0, "created_count": 0, "existing_count": 0, "error": "tenant_not_found"}
        return send_document_review_reminders(tenant=tenant, window_days=window_days, dry_run=dry_run).as_dict()
    aggregate = {"scanned_assets": 0, "recipient_count": 0, "created_count": 0, "existing_count": 0, "dry_run": dry_run, "tenants": {}}
    for tenant in Tenant.objects.filter(status=Tenant.Status.ACTIVE).iterator():
        result = send_document_review_reminders(tenant=tenant, window_days=window_days, dry_run=dry_run).as_dict()
        aggregate["tenants"][tenant.slug] = result
        for key in ["scanned_assets", "recipient_count", "created_count", "existing_count"]:
            aggregate[key] += int(result.get(key) or 0)
    return aggregate


def deliver_media_audit_reports_scheduled(*, tenant_slug: str | None = None, period_days: int | None = None, dry_run: bool = False) -> dict:
    from .audit_delivery import scheduled_media_audit_report_delivery

    return scheduled_media_audit_report_delivery(tenant_slug=tenant_slug, period_days=period_days, dry_run=dry_run)


if shared_task is not None:  # pragma: no cover - exercised with Celery installed
    @shared_task(name="documents.process_media_jobs")
    def process_media_jobs_task(tenant_slug: str | None = None, limit: int | None = None) -> dict:
        return process_media_jobs_scheduled(tenant_slug=tenant_slug, limit=limit)

    @shared_task(name="documents.flag_due_lifecycle")
    def flag_due_document_lifecycle_task(tenant_slug: str | None = None) -> dict:
        return flag_due_documents_scheduled(tenant_slug=tenant_slug)

    @shared_task(name="documents.purge_archived_media")
    def purge_archived_media_task(tenant_slug: str | None = None, force: bool = False, limit: int | None = None) -> dict:
        return purge_archived_media_scheduled(tenant_slug=tenant_slug, force=force, limit=limit)

    @shared_task(name="documents.queue_due_derivatives")
    def queue_due_document_derivatives_task(tenant_slug: str | None = None, limit: int | None = None) -> dict:
        return queue_due_document_derivatives_scheduled(tenant_slug=tenant_slug, limit=limit)


    @shared_task(name="documents.process_cdn_invalidations")
    def process_cdn_invalidations_task(tenant_slug: str | None = None, limit: int | None = None) -> dict:
        return process_cdn_invalidations_scheduled(tenant_slug=tenant_slug, limit=limit)

    @shared_task(name="documents.emit_media_billing_events")
    def emit_media_billing_events_task(tenant_slug: str | None = None, limit: int | None = None, snapshot: bool = True) -> dict:
        return emit_media_billing_events_scheduled(tenant_slug=tenant_slug, limit=limit, snapshot=snapshot)

    @shared_task(name="documents.send_review_reminders")
    def send_document_review_reminders_task(tenant_slug: str | None = None, window_days: int | None = None, dry_run: bool = False) -> dict:
        return send_document_review_reminders_scheduled(tenant_slug=tenant_slug, window_days=window_days, dry_run=dry_run)


    @shared_task(name="documents.deliver_media_audit_reports")
    def deliver_media_audit_reports_task(tenant_slug: str | None = None, period_days: int | None = None, dry_run: bool = False) -> dict:
        return deliver_media_audit_reports_scheduled(tenant_slug=tenant_slug, period_days=period_days, dry_run=dry_run)
