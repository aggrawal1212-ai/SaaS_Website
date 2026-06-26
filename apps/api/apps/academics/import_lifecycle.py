from __future__ import annotations

from collections import Counter
from importlib import import_module
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.audit.services import record as audit_record
from apps.academics.models import MasterDataImportBatch


_MODEL_PATHS = {
    "academics.department": "apps.academics.models.Department",
    "academics.program": "apps.academics.models.Program",
    "academics.fee_structure": "apps.academics.models.FeeStructure",
    "people.profile": "apps.people.models.PeopleProfile",
    "public_site.page": "apps.public_site.models.PublicPage",
    "committees.committee": "apps.committees.models.Committee",
    "committees.member": "apps.committees.models.CommitteeMember",
    "documents.category": "apps.documents.models.DocumentCategory",
    "documents.file_asset": "apps.documents.models.FileAsset",
    "disclosures.item": "apps.disclosures.models.TenantDisclosureItem",
    "disclosures.version": "apps.disclosures.models.TenantDisclosureVersion",
    "disclosures.document": "apps.disclosures.models.TenantDisclosureDocument",
}


def initialise_import_lifecycle_result(result) -> None:
    if not hasattr(result, "mutation_log"):
        setattr(result, "mutation_log", [])
    if not hasattr(result, "reconciliation"):
        setattr(result, "reconciliation", {})


def record_import_mutation(
    result,
    *,
    sheet: str,
    model_label: str,
    obj,
    action: str,
    display: str = "",
    lookup: dict[str, Any] | None = None,
    rollback_supported: bool = True,
) -> None:
    """Record a safe, tenant-scoped import mutation in the saved batch report.

    The log stores object IDs and human-readable context, not raw uploaded file
    contents. Rollback intentionally supports created records only; updated rows
    are reported but not reverted without a stronger snapshot model.
    """
    initialise_import_lifecycle_result(result)
    if obj is None:
        return
    result.mutation_log.append(
        {
            "sheet": sheet,
            "model": model_label,
            "id": str(getattr(obj, "id", "")),
            "action": "created" if action == "created" else "updated",
            "display": display or str(obj),
            "lookup": lookup or {},
            "rollback_supported": bool(rollback_supported and action == "created"),
        }
    )


def build_import_lifecycle_payload(result) -> dict[str, Any]:
    initialise_import_lifecycle_result(result)
    mutation_log = list(getattr(result, "mutation_log", []))
    by_sheet = Counter(entry.get("sheet") or "Unknown" for entry in mutation_log)
    by_model_action = Counter(f"{entry.get('model')}:{entry.get('action')}" for entry in mutation_log)
    created_records = [entry for entry in mutation_log if entry.get("action") == "created"]
    updated_records = [entry for entry in mutation_log if entry.get("action") == "updated"]
    return {
        "mutation_log": mutation_log,
        "reconciliation": {
            "created_records": len(created_records),
            "updated_records": len(updated_records),
            "updates_are_not_rollback_reversible": bool(updated_records),
            "rollback_supported_created_records": sum(1 for entry in created_records if entry.get("rollback_supported")),
        },
        "sheet_counters": dict(sorted(by_sheet.items())),
        "model_action_counters": dict(sorted(by_model_action.items())),
    }


def issue_groups_by_sheet(*issue_lists: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for issues in issue_lists:
        for issue in issues or []:
            sheet = str(issue.get("sheet") or "Workbook")
            bucket = grouped.setdefault(sheet, {"sheet": sheet, "count": 0, "issues": []})
            bucket["count"] += 1
            bucket["issues"].append(issue)
    return sorted(grouped.values(), key=lambda item: item["sheet"])


def import_batch_summary_payload(batch: MasterDataImportBatch) -> dict[str, Any]:
    report = batch.report or {}
    validation_errors = batch.validation_errors or report.get("validation_errors", []) or []
    warnings = batch.warnings or report.get("warnings", []) or []
    skipped_rows = batch.skipped_rows or report.get("skipped_rows", []) or []
    reconciliation = report.get("reconciliation", {}) or {}
    rollback = report.get("rollback") or None
    mutation_log = report.get("mutation_log", []) or []
    return {
        "has_validation_errors": bool(validation_errors),
        "validation_error_count": len(validation_errors),
        "warning_count": len(warnings),
        "skipped_row_count": len(skipped_rows),
        "issue_count": len(validation_errors) + len(warnings) + len(skipped_rows),
        "created_records": int(reconciliation.get("created_records") or 0),
        "updated_records": int(reconciliation.get("updated_records") or 0),
        "rollback_supported_created_records": int(reconciliation.get("rollback_supported_created_records") or 0),
        "updates_are_not_rollback_reversible": bool(reconciliation.get("updates_are_not_rollback_reversible")),
        "rollback_status": rollback.get("status") if isinstance(rollback, dict) else "not_started",
        "rollback_deleted_count": int(rollback.get("deleted_count") or 0) if isinstance(rollback, dict) else 0,
        "rollback_skipped_count": int(rollback.get("skipped_count") or 0) if isinstance(rollback, dict) else 0,
        "rollback_blocked_count": int(rollback.get("blocked_count") or 0) if isinstance(rollback, dict) else 0,
        "mutation_count": len(mutation_log),
        "sheet_counters": report.get("sheet_counters", {}) or {},
        "model_action_counters": report.get("model_action_counters", {}) or {},
    }


def import_batch_detail_payload(batch: MasterDataImportBatch) -> dict[str, Any]:
    report = batch.report or {}
    return {
        "summary": import_batch_summary_payload(batch),
        "issues_by_sheet": issue_groups_by_sheet(
            batch.validation_errors or report.get("validation_errors", []) or [],
            batch.warnings or report.get("warnings", []) or [],
            batch.skipped_rows or report.get("skipped_rows", []) or [],
        ),
        "mutation_log": report.get("mutation_log", []) or [],
        "rollback": report.get("rollback") or None,
    }


def batch_error_report_payload(batch: MasterDataImportBatch) -> dict[str, Any]:
    report = batch.report or {}
    return {
        "import_batch_id": str(batch.id),
        "tenant_id": str(batch.tenant_id),
        "filename": batch.original_filename,
        "mode": batch.mode,
        "status": batch.status,
        "dry_run": batch.dry_run,
        "source_format": batch.source_format,
        "rows_seen": batch.rows_seen,
        "rows_ready": batch.rows_ready,
        "rows_imported": batch.rows_imported,
        "validation_errors": batch.validation_errors or report.get("validation_errors", []),
        "warnings": batch.warnings or report.get("warnings", []),
        "skipped_rows": batch.skipped_rows or report.get("skipped_rows", []),
        "sheet_counters": report.get("sheet_counters", {}),
        "model_action_counters": report.get("model_action_counters", {}),
        "reconciliation": report.get("reconciliation", {}),
    }


@transaction.atomic
def rollback_master_data_import_batch(tenant, batch: MasterDataImportBatch, *, actor=None) -> dict[str, Any]:
    if batch.tenant_id != tenant.id:
        raise ValueError("Import batch does not belong to the current institution.")
    if batch.mode != MasterDataImportBatch.Mode.IMPORT or batch.dry_run:
        return _rollback_response(batch, status="not_applicable", reason="Only committed import batches can be rolled back.")

    report = dict(batch.report or {})
    existing = report.get("rollback") or {}
    if existing.get("status") == "completed":
        return existing

    mutations = list(report.get("mutation_log") or [])
    deleted: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []

    for entry in reversed(mutations):
        if entry.get("action") != "created" or not entry.get("rollback_supported", False):
            skipped.append({**_public_entry(entry), "reason": "Only records created by this import are rollback candidates."})
            continue
        model = _model_for_label(entry.get("model"))
        if model is None:
            skipped.append({**_public_entry(entry), "reason": "Rollback model is not registered."})
            continue
        obj = model.objects.filter(pk=entry.get("id")).first()
        if obj is None:
            skipped.append({**_public_entry(entry), "reason": "Record no longer exists."})
            continue
        if hasattr(obj, "tenant_id") and obj.tenant_id != tenant.id:
            blocked.append({**_public_entry(entry), "reason": "Record belongs to another institution; rollback refused."})
            continue
        if getattr(obj, "updated_at", None) and obj.updated_at > batch.created_at:
            skipped.append({**_public_entry(entry), "reason": "Record was modified after this import batch and was not deleted."})
            continue
        obj.delete()
        deleted.append(_public_entry(entry))

    status = "blocked" if blocked else "completed"
    payload = {
        "status": status,
        "rolled_back_at": timezone.now().isoformat(),
        "import_batch_id": str(batch.id),
        "deleted_count": len(deleted),
        "skipped_count": len(skipped),
        "blocked_count": len(blocked),
        "deleted": deleted,
        "skipped": skipped,
        "blocked": blocked,
        "policy": "Created records are deleted only when they still belong to this institution and were not modified after the import batch was saved. Updated records are reported but not reverted.",
    }
    report["rollback"] = payload
    batch.report = report
    batch.save(update_fields=["report", "updated_at"])
    audit_record("master_data.rollback", tenant=tenant, actor=actor, obj=batch, after=payload)
    return payload


def _rollback_response(batch, *, status: str, reason: str) -> dict[str, Any]:
    return {"status": status, "import_batch_id": str(batch.id), "reason": reason, "deleted_count": 0, "skipped_count": 0, "blocked_count": 0}


def _public_entry(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "sheet": entry.get("sheet", ""),
        "model": entry.get("model", ""),
        "id": entry.get("id", ""),
        "display": entry.get("display", ""),
        "action": entry.get("action", ""),
    }


def _model_for_label(model_label: str | None):
    path = _MODEL_PATHS.get(model_label or "")
    if not path:
        return None
    module_path, class_name = path.rsplit(".", 1)
    module = import_module(module_path)
    return getattr(module, class_name)
