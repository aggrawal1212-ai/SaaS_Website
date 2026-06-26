"""Tenant-scoped audit export helpers."""

from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook

from .serializers import AuditLogSerializer

AUDIT_EXPORT_HEADERS = [
    "Created At",
    "Actor",
    "Actor Email",
    "Action",
    "Action Label",
    "Category",
    "Risk Level",
    "Object Type",
    "Object ID",
    "Object Label",
    "Summary",
    "IP Address",
]


def audit_logs_xlsx_bytes(queryset) -> bytes:
    """Build a read-only XLSX export for an already tenant-filtered queryset."""

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Audit Logs"
    sheet.append(AUDIT_EXPORT_HEADERS)

    for audit_log in queryset.select_related("actor_user", "tenant").order_by("-created_at"):
        serialized = AuditLogSerializer(audit_log).data
        actor = serialized.get("actor") or {}
        sheet.append(
            [
                audit_log.created_at.isoformat() if audit_log.created_at else "",
                serialized.get("actor_display") or "",
                actor.get("email") or "",
                audit_log.action,
                serialized.get("action_label") or "",
                serialized.get("category_label") or serialized.get("category") or "",
                serialized.get("risk_level") or "",
                audit_log.object_type,
                str(audit_log.object_id) if audit_log.object_id else "",
                serialized.get("object_label") or "",
                serialized.get("summary") or "",
                audit_log.ip_address,
            ]
        )

    for index, header in enumerate(AUDIT_EXPORT_HEADERS, start=1):
        sheet.column_dimensions[sheet.cell(row=1, column=index).column_letter].width = max(
            14, min(44, len(header) + 4)
        )

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()
