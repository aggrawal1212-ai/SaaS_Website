"""CSV import/export for document metadata governance.

Binary files remain in the document library. This module only round-trips safe
metadata that an admin can review in spreadsheet form.
"""
from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterable

from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import TenantUserMembership, User

from .models import DocumentCategory, DocumentLifecycleEvent, FileAsset
from .services import create_lifecycle_event
from .lifecycle import asset_snapshot

EXPORT_COLUMNS = [
    "id",
    "original_filename",
    "category_key",
    "visibility",
    "lifecycle_status",
    "document_owner_email",
    "review_due_at",
    "expires_at",
    "title",
    "alt_text",
    "caption",
    "tags",
    "notes",
    "asset_type",
    "storage_backend",
    "size_bytes",
    "public_download_count",
    "created_at",
    "updated_at",
]
IMPORT_UPDATE_COLUMNS = {
    "category_key",
    "visibility",
    "lifecycle_status",
    "document_owner_email",
    "review_due_at",
    "expires_at",
    "title",
    "alt_text",
    "caption",
    "tags",
    "notes",
    "asset_type",
}


@dataclass(frozen=True)
class MetadataImportResult:
    checked: int
    updated: int
    skipped: int
    conflict_count: int
    conflicts: list[dict[str, Any]]
    errors: list[dict[str, Any]]
    dry_run: bool
    force: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "checked": self.checked,
            "updated": self.updated,
            "skipped": self.skipped,
            "conflict_count": self.conflict_count,
            "conflicts": self.conflicts,
            "errors": self.errors,
            "dry_run": self.dry_run,
            "force": self.force,
        }


def export_document_metadata_csv_response(queryset: Iterable[FileAsset], *, actor=None) -> HttpResponse:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=EXPORT_COLUMNS)
    writer.writeheader()
    exported_ids = []
    for asset in queryset:
        metadata = asset.metadata if isinstance(asset.metadata, dict) else {}
        writer.writerow({
            "id": str(asset.id),
            "original_filename": asset.original_filename,
            "category_key": getattr(asset.category, "key", "") or "",
            "visibility": asset.visibility,
            "lifecycle_status": asset.lifecycle_status,
            "document_owner_email": getattr(asset.document_owner, "email", "") or "",
            "review_due_at": asset.review_due_at.isoformat() if asset.review_due_at else "",
            "expires_at": asset.expires_at.isoformat() if asset.expires_at else "",
            "title": metadata.get("title", ""),
            "alt_text": metadata.get("alt_text", ""),
            "caption": metadata.get("caption", ""),
            "tags": _csv_tags(metadata.get("tags")),
            "notes": metadata.get("notes", metadata.get("description", "")),
            "asset_type": metadata.get("asset_type", ""),
            "storage_backend": asset.storage_backend,
            "size_bytes": asset.size_bytes,
            "public_download_count": asset.public_download_count,
            "created_at": asset.created_at.isoformat() if asset.created_at else "",
            "updated_at": asset.updated_at.isoformat() if asset.updated_at else "",
        })
        exported_ids.append(str(asset.id))
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="document-metadata-export.csv"'
    # This header gives automated tests/UI a cheap way to assert scope without
    # parsing the CSV body.
    response["X-Document-Metadata-Count"] = str(len(exported_ids))
    return response


def parse_document_metadata_csv(content) -> list[dict[str, Any]]:
    if hasattr(content, "read"):
        raw = content.read()
    else:
        raw = content
    if isinstance(raw, bytes):
        text = raw.decode("utf-8-sig")
    else:
        text = str(raw or "")
    if not text.strip():
        raise ValidationError({"file": "CSV file is empty."})
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or "id" not in reader.fieldnames:
        raise ValidationError({"file": "CSV must include an id column from the metadata export."})
    return [dict(row) for row in reader]


@transaction.atomic
def import_document_metadata_csv(*, tenant, actor, content, dry_run: bool = False, force: bool = False) -> MetadataImportResult:
    rows = parse_document_metadata_csv(content)
    updated = 0
    skipped = 0
    conflicts: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    categories_by_key = {row.key: row for row in DocumentCategory.objects.filter(tenant=tenant)}
    users_by_email = {
        row.user.email.lower(): row.user
        for row in TenantUserMembership.objects.filter(tenant=tenant, status=TenantUserMembership.Status.ACTIVE).select_related("user")
    }
    allowed_visibility = {choice for choice, _label in FileAsset.Visibility.choices}
    allowed_status = {choice for choice, _label in FileAsset.LifecycleStatus.choices if choice != FileAsset.LifecycleStatus.REPLACED}

    for index, row in enumerate(rows, start=2):
        row_id = (row.get("id") or "").strip()
        try:
            if not row_id:
                raise ValidationError("Missing id.")
            asset = FileAsset.objects.select_related("category", "document_owner").get(id=row_id, tenant=tenant)
            before = asset_snapshot(asset)
            conflict = _row_conflict(asset, row)
            if conflict and not force:
                conflicts.append({"row": index, "id": row_id, **conflict})
                skipped += 1
                continue
            changed_fields: list[str] = []

            if "category_key" in row:
                key = (row.get("category_key") or "").strip()
                new_category = categories_by_key.get(key) if key else None
                if key and new_category is None:
                    raise ValidationError(f"Unknown category_key: {key}")
                if asset.category_id != getattr(new_category, "id", None):
                    asset.category = new_category
                    changed_fields.append("category")

            if "visibility" in row:
                visibility = (row.get("visibility") or asset.visibility).strip()
                if visibility not in allowed_visibility:
                    raise ValidationError(f"Invalid visibility: {visibility}")
                if asset.visibility != visibility:
                    asset.visibility = visibility
                    changed_fields.append("visibility")

            if "lifecycle_status" in row:
                status = (row.get("lifecycle_status") or asset.lifecycle_status).strip()
                if status not in allowed_status:
                    raise ValidationError(f"Invalid lifecycle_status: {status}")
                if asset.lifecycle_status != status:
                    asset.lifecycle_status = status
                    changed_fields.append("lifecycle_status")

            if "document_owner_email" in row:
                email = (row.get("document_owner_email") or "").strip().lower()
                owner = users_by_email.get(email) if email else None
                if email and owner is None:
                    raise ValidationError(f"Unknown active tenant user: {email}")
                if asset.document_owner_id != getattr(owner, "id", None):
                    asset.document_owner = owner
                    changed_fields.append("document_owner")

            if "review_due_at" in row:
                value = _parse_date(row.get("review_due_at"))
                if asset.review_due_at != value:
                    asset.review_due_at = value
                    changed_fields.append("review_due_at")
            if "expires_at" in row:
                value = _parse_date(row.get("expires_at"))
                if asset.expires_at != value:
                    asset.expires_at = value
                    changed_fields.append("expires_at")
            if asset.review_due_at and asset.expires_at and asset.review_due_at > asset.expires_at:
                raise ValidationError("review_due_at cannot be after expires_at.")

            metadata = asset.metadata if isinstance(asset.metadata, dict) else {}
            for key in ["title", "alt_text", "caption", "notes", "asset_type"]:
                if key in row:
                    value = (row.get(key) or "").strip()
                    if (metadata.get(key) or "") != value:
                        metadata[key] = value
                        changed_fields.append(f"metadata.{key}")
            if "tags" in row:
                tags = _parse_tags(row.get("tags"))
                if metadata.get("tags") != tags:
                    metadata["tags"] = tags
                    changed_fields.append("metadata.tags")
            if changed_fields:
                asset.metadata = metadata
                if not dry_run:
                    asset.save(update_fields=[
                        "category", "visibility", "lifecycle_status", "document_owner",
                        "review_due_at", "expires_at", "metadata", "updated_at",
                    ])
                    create_lifecycle_event(
                        asset,
                        DocumentLifecycleEvent.EventType.METADATA_IMPORTED,
                        actor=actor,
                        before=before,
                        after={"changed_fields": sorted(set(changed_fields)), "row_number": index, "conflict_overridden": bool(conflict), "snapshot": asset_snapshot(asset)},
                        note="Document metadata imported from CSV.",
                    )
                updated += 1
            else:
                skipped += 1
        except FileAsset.DoesNotExist:
            errors.append({"row": index, "id": row_id, "error": "Document not found in current tenant."})
        except Exception as exc:
            detail = getattr(exc, "detail", None)
            errors.append({"row": index, "id": row_id, "error": str(detail if detail is not None else exc)})
    if dry_run:
        transaction.set_rollback(True)
    return MetadataImportResult(checked=len(rows), updated=updated, skipped=skipped, conflict_count=len(conflicts), conflicts=conflicts, errors=errors, dry_run=dry_run, force=force)


def metadata_template_csv_response() -> HttpResponse:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=EXPORT_COLUMNS)
    writer.writeheader()
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="document-metadata-template.csv"'
    return response



def _row_conflict(asset: FileAsset, row: dict[str, Any]) -> dict[str, Any] | None:
    """Detect stale spreadsheet edits using the exported updated_at value.

    Admins often download metadata CSV, edit it in Excel, then upload it later.
    If the document was changed in the meantime, applying the row silently can
    overwrite another user's governance update. A stale row is skipped unless the
    caller passes force=true.
    """

    exported_updated_at = (row.get("updated_at") or "").strip()
    if not exported_updated_at:
        return None
    try:
        exported_dt = datetime.fromisoformat(exported_updated_at.replace("Z", "+00:00"))
    except ValueError:
        raise ValidationError(f"Invalid updated_at '{exported_updated_at}'. Re-export metadata or use force import.")
    current = asset.updated_at
    if timezone.is_naive(exported_dt):
        exported_dt = timezone.make_aware(exported_dt, timezone.get_current_timezone())
    if timezone.is_naive(current):
        current = timezone.make_aware(current, timezone.get_current_timezone())
    # SQLite/test backends can round microseconds differently; one second is a
    # practical spreadsheet-safe tolerance.
    if abs((current - exported_dt).total_seconds()) > 1:
        return {
            "type": "stale_row",
            "message": "Document was modified after this CSV was exported.",
            "exported_updated_at": exported_dt.isoformat(),
            "current_updated_at": current.isoformat(),
        }
    return None

def _parse_date(value):
    value = (value or "").strip()
    if not value:
        return None
    try:
        return datetime.fromisoformat(value).date()
    except ValueError as exc:
        raise ValidationError(f"Invalid date '{value}'. Use YYYY-MM-DD.") from exc


def _parse_tags(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value).strip()
    if not text:
        return []
    if text.startswith("["):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(item).strip() for item in parsed if str(item).strip()]
        except ValueError:
            pass
    return [part.strip() for part in text.split(",") if part.strip()]


def _csv_tags(value) -> str:
    if isinstance(value, list):
        return ", ".join(str(item) for item in value if str(item).strip())
    return str(value or "")
