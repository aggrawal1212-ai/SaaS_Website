from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from django.template.defaultfilters import slugify
from django.utils import timezone

from apps.disclosures.models import (
    DisclosureItemDefinition,
    TenantDisclosureDocument,
    TenantDisclosureItem,
    TenantDisclosureVersion,
)
from apps.documents.models import DocumentCategory, FileAsset
from .import_lifecycle import record_import_mutation


DOCUMENT_CATEGORY_SHEET_TITLES = {"document categories", "document category", "document taxonomy", "document folders"}
DOCUMENT_SHEET_TITLES = {"documents", "document files", "file assets", "media documents"}
DISCLOSURE_ITEM_SHEET_TITLES = {"disclosure items", "disclosures", "ugc disclosures", "compliance disclosures"}
DISCLOSURE_ATTACHMENT_SHEET_TITLES = {"disclosure attachments", "disclosure documents", "document disclosure mapping", "disclosure document mapping"}

DOCUMENT_CATEGORY_HEADERS = [
    "Category Key",
    "Category Name",
    "Description",
    "Audience",
    "Public By Default",
    "Sequence",
    "Active",
]

DOCUMENT_HEADERS = [
    "File Asset ID",
    "Document Ref",
    "Document Title",
    "Original Filename",
    "Category Key",
    "Visibility",
    "MIME Type",
    "Size Bytes",
    "Checksum",
    "Description",
    "Tags",
]

DISCLOSURE_ITEM_HEADERS = [
    "Disclosure Code",
    "Title",
    "Content Body",
    "Status",
    "Applicability",
    "Not Applicable Reason",
    "Structured Data JSON",
    "External Links JSON",
    "Change Summary",
]

DISCLOSURE_ATTACHMENT_HEADERS = [
    "Disclosure Code",
    "File Asset ID",
    "Document Ref",
    "Document Label",
    "Is Primary",
]

DOCUMENT_CATEGORY_SAMPLE_ROWS = [
    {
        "Category Key": "ugc-disclosures",
        "Category Name": "UGC Disclosures",
        "Description": "Public compliance and statutory disclosure documents.",
        "Audience": "compliance",
        "Public By Default": "Yes",
        "Sequence": "10",
        "Active": "Yes",
    },
    {
        "Category Key": "academic-documents",
        "Category Name": "Academic Documents",
        "Description": "Calendars, ordinances, syllabi, and academic notices.",
        "Audience": "public",
        "Public By Default": "No",
        "Sequence": "20",
        "Active": "Yes",
    },
]

DOCUMENT_SAMPLE_ROWS = [
    {
        "File Asset ID": "",
        "Document Ref": "ACT-STATUTES-2026",
        "Document Title": "Act and Statutes 2026",
        "Original Filename": "act-and-statutes-2026.pdf",
        "Category Key": "ugc-disclosures",
        "Visibility": "tenant_private",
        "MIME Type": "application/pdf",
        "Size Bytes": "0",
        "Checksum": "",
        "Description": "Metadata row for a document that can later be replaced with an uploaded file asset.",
        "Tags": "ugc; statutes",
    },
]

DISCLOSURE_ITEM_SAMPLE_ROWS = [
    {
        "Disclosure Code": "UGC-A-02",
        "Title": "Act and Statutes or MoA",
        "Content Body": "Attach the latest Act, Statutes, or MoA document.",
        "Status": "draft",
        "Applicability": "applicable",
        "Not Applicable Reason": "",
        "Structured Data JSON": "{}",
        "External Links JSON": "[]",
        "Change Summary": "Initial import draft.",
    },
]

DISCLOSURE_ATTACHMENT_SAMPLE_ROWS = [
    {
        "Disclosure Code": "UGC-A-02",
        "File Asset ID": "",
        "Document Ref": "ACT-STATUTES-2026",
        "Document Label": "Act and Statutes PDF",
        "Is Primary": "Yes",
    },
]

_DOCUMENT_CATEGORY_HEADER_ALIASES = {
    "category key": "category_key",
    "key": "category_key",
    "category code": "category_key",
    "category name": "category_name",
    "name": "category_name",
    "description": "description",
    "audience": "audience",
    "public by default": "public_by_default",
    "public default": "public_by_default",
    "sequence": "sequence",
    "order": "sequence",
    "active": "is_active",
    "is active": "is_active",
}

_DOCUMENT_HEADER_ALIASES = {
    "file asset id": "file_asset_id",
    "asset id": "file_asset_id",
    "document id": "file_asset_id",
    "document ref": "document_ref",
    "document reference": "document_ref",
    "document key": "document_ref",
    "document title": "document_title",
    "title": "document_title",
    "original filename": "original_filename",
    "filename": "original_filename",
    "file name": "original_filename",
    "category key": "category_key",
    "category": "category_key",
    "category id": "category_id",
    "visibility": "visibility",
    "mime type": "mime_type",
    "content type": "mime_type",
    "size bytes": "size_bytes",
    "file size": "size_bytes",
    "checksum": "checksum",
    "description": "description",
    "tags": "tags",
    "metadata json": "metadata_json",
}

_DISCLOSURE_ITEM_HEADER_ALIASES = {
    "disclosure code": "disclosure_code",
    "item code": "disclosure_code",
    "ugc code": "disclosure_code",
    "code": "disclosure_code",
    "title": "title",
    "content body": "content_body",
    "body": "content_body",
    "description": "content_body",
    "status": "status",
    "applicability": "applicability_status",
    "applicability status": "applicability_status",
    "not applicable reason": "not_applicable_reason",
    "na reason": "not_applicable_reason",
    "structured data json": "structured_data_json",
    "structured json": "structured_data_json",
    "external links json": "external_links_json",
    "links json": "external_links_json",
    "change summary": "change_summary",
}

_DISCLOSURE_ATTACHMENT_HEADER_ALIASES = {
    "disclosure code": "disclosure_code",
    "item code": "disclosure_code",
    "ugc code": "disclosure_code",
    "code": "disclosure_code",
    "file asset id": "file_asset_id",
    "asset id": "file_asset_id",
    "document id": "file_asset_id",
    "document ref": "document_ref",
    "document reference": "document_ref",
    "document key": "document_ref",
    "document label": "document_label",
    "label": "document_label",
    "is primary": "is_primary",
    "primary": "is_primary",
}

_DOCUMENT_COUNTERS = [
    "document_categories_created",
    "document_categories_updated",
    "documents_created",
    "documents_updated",
    "disclosure_items_created",
    "disclosure_items_updated",
    "disclosure_documents_created",
    "disclosure_documents_updated",
]


@dataclass
class ParsedDocumentCategoryRow:
    row_number: int
    fields: dict[str, str]
    raw: dict[str, str]
    sheet_name: str = "Document Categories"

    @property
    def category_key(self) -> str:
        return _clean(self.fields.get("category_key"))

    @property
    def category_name(self) -> str:
        return _clean(self.fields.get("category_name"))


@dataclass
class ParsedDocumentRow:
    row_number: int
    fields: dict[str, str]
    raw: dict[str, str]
    sheet_name: str = "Documents"

    @property
    def file_asset_id(self) -> str:
        return _clean(self.fields.get("file_asset_id"))

    @property
    def document_ref(self) -> str:
        return _clean(self.fields.get("document_ref"))

    @property
    def original_filename(self) -> str:
        return _clean(self.fields.get("original_filename"))


@dataclass
class ParsedDisclosureItemRow:
    row_number: int
    fields: dict[str, str]
    raw: dict[str, str]
    sheet_name: str = "Disclosure Items"

    @property
    def disclosure_code(self) -> str:
        return _clean(self.fields.get("disclosure_code"))


@dataclass
class ParsedDisclosureAttachmentRow:
    row_number: int
    fields: dict[str, str]
    raw: dict[str, str]
    sheet_name: str = "Disclosure Attachments"

    @property
    def disclosure_code(self) -> str:
        return _clean(self.fields.get("disclosure_code"))

    @property
    def file_asset_id(self) -> str:
        return _clean(self.fields.get("file_asset_id"))

    @property
    def document_ref(self) -> str:
        return _clean(self.fields.get("document_ref"))


def initialise_document_disclosure_result(result) -> None:
    for name in [
        "document_category_rows",
        "document_rows",
        "disclosure_item_rows",
        "disclosure_attachment_rows",
    ]:
        if not hasattr(result, name):
            setattr(result, name, [])
    for name in _DOCUMENT_COUNTERS:
        if not hasattr(result, name):
            setattr(result, name, 0)


def document_disclosure_result_payload(result) -> dict[str, Any]:
    initialise_document_disclosure_result(result)
    return {name: getattr(result, name, 0) for name in _DOCUMENT_COUNTERS}


def reset_document_disclosure_counters(result) -> None:
    initialise_document_disclosure_result(result)
    for name in _DOCUMENT_COUNTERS:
        setattr(result, name, 0)


def append_document_disclosure_sample_sheets(workbook) -> None:
    _append_workbook_sheet(workbook, "Document Categories", DOCUMENT_CATEGORY_HEADERS, DOCUMENT_CATEGORY_SAMPLE_ROWS)
    _append_workbook_sheet(workbook, "Documents", DOCUMENT_HEADERS, DOCUMENT_SAMPLE_ROWS)
    _append_workbook_sheet(workbook, "Disclosure Items", DISCLOSURE_ITEM_HEADERS, DISCLOSURE_ITEM_SAMPLE_ROWS)
    _append_workbook_sheet(workbook, "Disclosure Attachments", DISCLOSURE_ATTACHMENT_HEADERS, DISCLOSURE_ATTACHMENT_SAMPLE_ROWS)


def append_document_disclosure_export_sheets(workbook, tenant) -> None:
    category_rows = []
    for category in DocumentCategory.objects.filter(tenant=tenant).order_by("sequence", "name"):
        category_rows.append({
            "Category Key": category.key,
            "Category Name": category.name,
            "Description": category.description,
            "Audience": category.audience,
            "Public By Default": _yes_no(category.public_by_default),
            "Sequence": str(category.sequence),
            "Active": _yes_no(category.is_active),
        })
    _append_workbook_sheet(workbook, "Document Categories", DOCUMENT_CATEGORY_HEADERS, category_rows)

    document_rows = []
    for asset in FileAsset.objects.filter(tenant=tenant).select_related("category").order_by("category__sequence", "category__name", "original_filename"):
        metadata = asset.metadata or {}
        document_rows.append({
            "File Asset ID": str(asset.id),
            "Document Ref": metadata.get("import_ref", ""),
            "Document Title": metadata.get("title", ""),
            "Original Filename": asset.original_filename,
            "Category Key": asset.category.key if asset.category_id else "",
            "Visibility": asset.visibility,
            "MIME Type": asset.mime_type,
            "Size Bytes": str(asset.size_bytes),
            "Checksum": asset.checksum,
            "Description": metadata.get("description", ""),
            "Tags": _tags_to_text(metadata.get("tags", "")),
        })
    _append_workbook_sheet(workbook, "Documents", DOCUMENT_HEADERS, document_rows)

    item_rows = []
    items = (
        TenantDisclosureItem.objects.filter(tenant=tenant)
        .select_related("definition__section", "current_version")
        .prefetch_related("versions")
        .order_by("definition__section__sequence", "definition__sequence")
    )
    for item in items:
        version = item.current_version or item.versions.first()
        item_rows.append({
            "Disclosure Code": item.definition.code,
            "Title": version.title if version and version.title else item.definition.title,
            "Content Body": version.content_body if version else "",
            "Status": item.status,
            "Applicability": item.applicability_status,
            "Not Applicable Reason": item.not_applicable_reason,
            "Structured Data JSON": json.dumps(version.structured_data or {}, ensure_ascii=False) if version else "{}",
            "External Links JSON": json.dumps(version.external_links or [], ensure_ascii=False) if version else "[]",
            "Change Summary": version.change_summary if version else "",
        })
    _append_workbook_sheet(workbook, "Disclosure Items", DISCLOSURE_ITEM_HEADERS, item_rows)

    attachment_rows = []
    attachments = (
        TenantDisclosureDocument.objects.filter(tenant=tenant)
        .select_related("version__item__definition", "file_asset")
        .order_by("version__item__definition__code", "-is_primary", "document_label")
    )
    for attachment in attachments:
        asset = attachment.file_asset
        metadata = asset.metadata or {}
        attachment_rows.append({
            "Disclosure Code": attachment.version.item.definition.code,
            "File Asset ID": str(asset.id),
            "Document Ref": metadata.get("import_ref", ""),
            "Document Label": attachment.document_label,
            "Is Primary": _yes_no(attachment.is_primary),
        })
    _append_workbook_sheet(workbook, "Disclosure Attachments", DISCLOSURE_ATTACHMENT_HEADERS, attachment_rows)


def read_document_disclosure_sheet(tenant, sheet, result) -> bool:
    initialise_document_disclosure_result(result)
    sheet_key = _normalise_header(sheet.title)
    if sheet_key in DOCUMENT_CATEGORY_SHEET_TITLES:
        _read_typed_sheet(sheet, result, _DOCUMENT_CATEGORY_HEADER_ALIASES, _append_validated_document_category_row)
        return True
    if sheet_key in DOCUMENT_SHEET_TITLES:
        _read_typed_sheet(sheet, result, _DOCUMENT_HEADER_ALIASES, _append_validated_document_row)
        return True
    if sheet_key in DISCLOSURE_ITEM_SHEET_TITLES:
        _read_typed_sheet(sheet, result, _DISCLOSURE_ITEM_HEADER_ALIASES, _append_validated_disclosure_item_row)
        return True
    if sheet_key in DISCLOSURE_ATTACHMENT_SHEET_TITLES:
        _read_typed_sheet(sheet, result, _DISCLOSURE_ATTACHMENT_HEADER_ALIASES, _append_validated_disclosure_attachment_row)
        return True
    return False


def validate_document_disclosure_references(tenant, result) -> None:
    initialise_document_disclosure_result(result)
    _validate_document_rows(tenant, result)
    _validate_disclosure_item_rows(tenant, result)
    _validate_disclosure_attachment_rows(tenant, result)
    _add_document_disclosure_duplicate_warnings(result)


def analyse_document_disclosure_rows(tenant, result) -> None:
    initialise_document_disclosure_result(result)
    for parsed in result.document_category_rows:
        exists = DocumentCategory.objects.filter(tenant=tenant, key__iexact=parsed.category_key).exists()
        setattr(result, "document_categories_updated" if exists else "document_categories_created", getattr(result, "document_categories_updated" if exists else "document_categories_created") + 1)
        result.rows_ready += 1
        _append_preview(result, parsed, {
            "record_type": "document_category",
            "category_key": parsed.category_key,
            "category": parsed.category_name,
            "category_action": "update" if exists else "create",
        })

    for parsed in result.document_rows:
        exists = _asset_for_document_row(tenant, parsed) is not None
        setattr(result, "documents_updated" if exists else "documents_created", getattr(result, "documents_updated" if exists else "documents_created") + 1)
        result.rows_ready += 1
        _append_preview(result, parsed, {
            "record_type": "document",
            "document_ref": parsed.document_ref,
            "filename": parsed.original_filename,
            "document_action": "update" if exists else "create",
        })

    for parsed in result.disclosure_item_rows:
        definition = _definition_for_code(parsed.disclosure_code)
        exists = bool(definition and TenantDisclosureItem.objects.filter(tenant=tenant, definition=definition).exists())
        setattr(result, "disclosure_items_updated" if exists else "disclosure_items_created", getattr(result, "disclosure_items_updated" if exists else "disclosure_items_created") + 1)
        result.rows_ready += 1
        _append_preview(result, parsed, {
            "record_type": "disclosure_item",
            "disclosure_code": parsed.disclosure_code,
            "disclosure_action": "update" if exists else "create",
        })

    for parsed in result.disclosure_attachment_rows:
        existing = _existing_disclosure_attachment(tenant, parsed)
        setattr(result, "disclosure_documents_updated" if existing else "disclosure_documents_created", getattr(result, "disclosure_documents_updated" if existing else "disclosure_documents_created") + 1)
        result.rows_ready += 1
        _append_preview(result, parsed, {
            "record_type": "disclosure_attachment",
            "disclosure_code": parsed.disclosure_code,
            "document_ref": parsed.document_ref,
            "attachment_action": "update" if existing else "create",
        })


def import_document_disclosure_rows(tenant, result, *, actor=None) -> None:
    initialise_document_disclosure_result(result)
    for parsed in result.document_category_rows:
        category, created = _upsert_document_category(tenant, parsed)
        if created:
            result.document_categories_created += 1
        else:
            result.document_categories_updated += 1
        record_import_mutation(
            result,
            sheet=parsed.sheet_name,
            model_label="documents.category",
            obj=category,
            action="created" if created else "updated",
            display=category.name,
            lookup={"key": category.key},
        )
        result.rows_imported += 1

    for parsed in result.document_rows:
        asset, created = _upsert_document_asset(tenant, parsed, actor=actor)
        if created:
            result.documents_created += 1
        else:
            result.documents_updated += 1
        record_import_mutation(
            result,
            sheet=parsed.sheet_name,
            model_label="documents.file_asset",
            obj=asset,
            action="created" if created else "updated",
            display=asset.original_filename,
            lookup={"document_ref": (asset.metadata or {}).get("import_ref", ""), "filename": asset.original_filename},
        )
        result.rows_imported += 1

    for parsed in result.disclosure_item_rows:
        item, created, version, version_created = _upsert_disclosure_item_and_draft(tenant, parsed, actor=actor)
        if created:
            result.disclosure_items_created += 1
        else:
            result.disclosure_items_updated += 1
        record_import_mutation(
            result,
            sheet=parsed.sheet_name,
            model_label="disclosures.item",
            obj=item,
            action="created" if created else "updated",
            display=item.definition.code,
            lookup={"disclosure_code": item.definition.code},
        )
        if version is not None:
            record_import_mutation(
                result,
                sheet=parsed.sheet_name,
                model_label="disclosures.version",
                obj=version,
                action="created" if version_created else "updated",
                display=f"{item.definition.code} v{version.version_number}",
                lookup={"disclosure_code": item.definition.code, "version_number": version.version_number},
            )
        result.rows_imported += 1

    for parsed in result.disclosure_attachment_rows:
        attachment, created, item, item_created, version, version_created = _upsert_disclosure_attachment(tenant, parsed, actor=actor)
        if item_created:
            record_import_mutation(
                result,
                sheet=parsed.sheet_name,
                model_label="disclosures.item",
                obj=item,
                action="created",
                display=item.definition.code,
                lookup={"disclosure_code": item.definition.code},
            )
        if version_created:
            record_import_mutation(
                result,
                sheet=parsed.sheet_name,
                model_label="disclosures.version",
                obj=version,
                action="created",
                display=f"{item.definition.code} v{version.version_number}",
                lookup={"disclosure_code": item.definition.code, "version_number": version.version_number},
            )
        if created:
            result.disclosure_documents_created += 1
        else:
            result.disclosure_documents_updated += 1
        record_import_mutation(
            result,
            sheet=parsed.sheet_name,
            model_label="disclosures.document",
            obj=attachment,
            action="created" if created else "updated",
            display=attachment.document_label or attachment.file_asset.original_filename,
            lookup={"disclosure_code": attachment.version.item.definition.code, "file_asset_id": str(attachment.file_asset_id)},
        )
        result.rows_imported += 1


def _append_workbook_sheet(workbook, title: str, headers: list[str], rows: list[dict[str, str]]):
    sheet = workbook.create_sheet(title)
    sheet.append(headers)
    for row in rows:
        sheet.append([row.get(header, "") for header in headers])
    for index, label in enumerate(headers, start=1):
        sheet.column_dimensions[sheet.cell(row=1, column=index).column_letter].width = max(14, min(38, len(str(label)) + 4))
    return sheet


def _read_typed_sheet(sheet, result, aliases: dict[str, str], row_handler) -> None:
    rows = sheet.iter_rows(values_only=True)
    try:
        header_values = next(rows)
    except StopIteration:
        return
    headers = [_clean(value) for value in header_values if _clean(value)]
    if not headers:
        result.skipped_rows.append({"sheet": sheet.title, "row": "1", "reason": "The sheet has no header row."})
        return
    _record_seen_headers(result, sheet.title, headers)
    header_map = _header_map(headers, aliases)
    row_handler(result, None, sheet.title, header_map=header_map)
    for row_number, values in enumerate(rows, start=2):
        raw = {headers[index]: values[index] if index < len(values) else "" for index in range(len(headers))}
        if not any(_clean(value) for value in raw.values()):
            continue
        result.rows_seen += 1
        fields = {canonical: _clean(raw.get(header, "")) for header, canonical in header_map.items()}
        row_handler(result, (row_number, fields, {key: _clean(value) for key, value in raw.items()}), sheet.title, header_map=header_map)


def _append_validated_document_category_row(result, payload, sheet_name: str, *, header_map: dict[str, str]) -> None:
    if payload is None:
        _require_headers(result, sheet_name, header_map, [("category_key", "Category Key"), ("category_name", "Category Name")])
        return
    row_number, fields, raw = payload
    parsed = ParsedDocumentCategoryRow(row_number=row_number, fields=fields, raw=raw, sheet_name=sheet_name)
    row_label = _row_label(parsed)
    errors = []
    if not parsed.category_key:
        errors.append({"sheet": sheet_name, "row": row_label, "column": "Category Key", "reason": "Category Key is required."})
    if not parsed.category_name:
        errors.append({"sheet": sheet_name, "row": row_label, "column": "Category Name", "reason": "Category Name is required."})
    if fields.get("audience") and _document_category_audience(fields["audience"]) not in dict(DocumentCategory.Audience.choices):
        errors.append({"sheet": sheet_name, "row": row_label, "column": "Audience", "reason": "Enter a valid audience such as public, student, faculty, staff, admin, or compliance."})
    if fields.get("sequence") and not _is_non_negative_integer(fields["sequence"]):
        errors.append({"sheet": sheet_name, "row": row_label, "column": "Sequence", "reason": "Enter a valid non-negative sequence number."})
    _append_or_skip(result, parsed, errors, "Document category row has validation errors and was not imported.", "document_category_rows")


def _append_validated_document_row(result, payload, sheet_name: str, *, header_map: dict[str, str]) -> None:
    if payload is None:
        return
    row_number, fields, raw = payload
    parsed = ParsedDocumentRow(row_number=row_number, fields=fields, raw=raw, sheet_name=sheet_name)
    row_label = _row_label(parsed)
    errors = []
    if not parsed.file_asset_id and not parsed.original_filename:
        errors.append({"sheet": sheet_name, "row": row_label, "column": "Original Filename", "reason": "Original Filename is required unless File Asset ID is supplied."})
    if parsed.file_asset_id and not _valid_uuid(parsed.file_asset_id):
        errors.append({"sheet": sheet_name, "row": row_label, "column": "File Asset ID", "reason": "Enter a valid file asset UUID."})
    if fields.get("visibility") and _file_visibility(fields["visibility"]) not in dict(FileAsset.Visibility.choices):
        errors.append({"sheet": sheet_name, "row": row_label, "column": "Visibility", "reason": "Enter one of public, tenant_private, or restricted."})
    if fields.get("size_bytes") and not _is_non_negative_integer(fields["size_bytes"]):
        errors.append({"sheet": sheet_name, "row": row_label, "column": "Size Bytes", "reason": "Enter a valid non-negative byte size."})
    if fields.get("metadata_json"):
        parsed_metadata = _parse_json_value(fields["metadata_json"], default={})
        if not isinstance(parsed_metadata, dict):
            errors.append({"sheet": sheet_name, "row": row_label, "column": "Metadata JSON", "reason": "Metadata JSON must be a JSON object."})
    _append_or_skip(result, parsed, errors, "Document row has validation errors and was not imported.", "document_rows")


def _append_validated_disclosure_item_row(result, payload, sheet_name: str, *, header_map: dict[str, str]) -> None:
    if payload is None:
        _require_headers(result, sheet_name, header_map, [("disclosure_code", "Disclosure Code")])
        return
    row_number, fields, raw = payload
    parsed = ParsedDisclosureItemRow(row_number=row_number, fields=fields, raw=raw, sheet_name=sheet_name)
    row_label = _row_label(parsed)
    errors = []
    if not parsed.disclosure_code:
        errors.append({"sheet": sheet_name, "row": row_label, "column": "Disclosure Code", "reason": "Disclosure Code is required."})
    if fields.get("status") and _safe_disclosure_import_status(fields["status"]) is None:
        errors.append({"sheet": sheet_name, "row": row_label, "column": "Status", "reason": "For XLSX import, use draft, changes_requested, not_started, not_applicable, or leave blank. Publishing must use the disclosure workflow."})
    if fields.get("applicability_status") and _disclosure_applicability(fields["applicability_status"]) not in dict(TenantDisclosureItem.Applicability.choices):
        errors.append({"sheet": sheet_name, "row": row_label, "column": "Applicability", "reason": "Enter applicable, not_applicable, or pending_decision."})
    if _disclosure_applicability(fields.get("applicability_status", "")) == TenantDisclosureItem.Applicability.NOT_APPLICABLE and not fields.get("not_applicable_reason"):
        errors.append({"sheet": sheet_name, "row": row_label, "column": "Not Applicable Reason", "reason": "A reason is required when applicability is not_applicable."})
    if fields.get("structured_data_json"):
        parsed_structured = _parse_json_value(fields["structured_data_json"], default={})
        if not isinstance(parsed_structured, dict):
            errors.append({"sheet": sheet_name, "row": row_label, "column": "Structured Data JSON", "reason": "Structured Data JSON must be a JSON object."})
    if fields.get("external_links_json"):
        parsed_links = _parse_json_value(fields["external_links_json"], default=[])
        if not isinstance(parsed_links, list):
            errors.append({"sheet": sheet_name, "row": row_label, "column": "External Links JSON", "reason": "External Links JSON must be a JSON array."})
    _append_or_skip(result, parsed, errors, "Disclosure item row has validation errors and was not imported.", "disclosure_item_rows")


def _append_validated_disclosure_attachment_row(result, payload, sheet_name: str, *, header_map: dict[str, str]) -> None:
    if payload is None:
        _require_headers(result, sheet_name, header_map, [("disclosure_code", "Disclosure Code")])
        return
    row_number, fields, raw = payload
    parsed = ParsedDisclosureAttachmentRow(row_number=row_number, fields=fields, raw=raw, sheet_name=sheet_name)
    row_label = _row_label(parsed)
    errors = []
    if not parsed.disclosure_code:
        errors.append({"sheet": sheet_name, "row": row_label, "column": "Disclosure Code", "reason": "Disclosure Code is required."})
    if not parsed.file_asset_id and not parsed.document_ref:
        errors.append({"sheet": sheet_name, "row": row_label, "column": "Document Ref", "reason": "Document Ref or File Asset ID is required."})
    if parsed.file_asset_id and not _valid_uuid(parsed.file_asset_id):
        errors.append({"sheet": sheet_name, "row": row_label, "column": "File Asset ID", "reason": "Enter a valid file asset UUID."})
    if fields.get("is_primary") and _parse_bool(fields["is_primary"], default=None) is None:
        errors.append({"sheet": sheet_name, "row": row_label, "column": "Is Primary", "reason": "Enter Yes or No."})
    _append_or_skip(result, parsed, errors, "Disclosure attachment row has validation errors and was not imported.", "disclosure_attachment_rows")


def _validate_document_rows(tenant, result) -> None:
    upload_category_keys = {_normalise_header(row.category_key) for row in result.document_category_rows if row.category_key}
    valid_rows = []
    for parsed in result.document_rows:
        row_label = _row_label(parsed)
        if parsed.file_asset_id:
            asset = FileAsset.objects.filter(pk=parsed.file_asset_id).first()
            if asset is None:
                _validation_error(result, parsed.sheet_name, row_label, "File Asset ID", "Referenced file asset was not found for this institution.")
                continue
            if asset.tenant_id != tenant.id:
                _validation_error(result, parsed.sheet_name, row_label, "File Asset ID", "Referenced file asset belongs to another institution and cannot be imported here.")
                continue
        category_id = parsed.fields.get("category_id", "")
        category_key = parsed.fields.get("category_key", "")
        if category_id:
            category = DocumentCategory.objects.filter(pk=category_id).first() if _valid_uuid(category_id) else None
            if category is None or category.tenant_id != tenant.id:
                _validation_error(result, parsed.sheet_name, row_label, "Category ID", "Referenced document category was not found for this institution.")
                continue
        elif category_key:
            exists = DocumentCategory.objects.filter(tenant=tenant, key__iexact=category_key).exists()
            if not exists and _normalise_header(category_key) not in upload_category_keys:
                _validation_error(result, parsed.sheet_name, row_label, "Category Key", "Referenced document category was not found in the database or Document Categories sheet.")
                continue
        valid_rows.append(parsed)
    result.document_rows = valid_rows


def _validate_disclosure_item_rows(tenant, result) -> None:
    valid_rows = []
    for parsed in result.disclosure_item_rows:
        row_label = _row_label(parsed)
        definition = _definition_for_code(parsed.disclosure_code)
        if definition is None:
            _validation_error(result, parsed.sheet_name, row_label, "Disclosure Code", "Referenced disclosure item definition was not found in the system catalogue.")
            continue
        applicability = _disclosure_applicability(parsed.fields.get("applicability_status", ""))
        if applicability == TenantDisclosureItem.Applicability.NOT_APPLICABLE and not definition.allow_not_applicable:
            _validation_error(result, parsed.sheet_name, row_label, "Applicability", "This mandatory disclosure item cannot be marked not_applicable.")
            continue
        valid_rows.append(parsed)
    result.disclosure_item_rows = valid_rows


def _validate_disclosure_attachment_rows(tenant, result) -> None:
    upload_document_refs = {_normalise_header(row.document_ref) for row in result.document_rows if row.document_ref}
    upload_asset_ids = {str(row.file_asset_id) for row in result.document_rows if row.file_asset_id}
    valid_rows = []
    for parsed in result.disclosure_attachment_rows:
        row_label = _row_label(parsed)
        if _definition_for_code(parsed.disclosure_code) is None:
            _validation_error(result, parsed.sheet_name, row_label, "Disclosure Code", "Referenced disclosure item definition was not found in the system catalogue.")
            continue
        if parsed.file_asset_id:
            asset = FileAsset.objects.filter(pk=parsed.file_asset_id).first()
            if asset is None:
                _validation_error(result, parsed.sheet_name, row_label, "File Asset ID", "Referenced file asset was not found for this institution.")
                continue
            if asset.tenant_id != tenant.id:
                _validation_error(result, parsed.sheet_name, row_label, "File Asset ID", "Referenced file asset belongs to another institution and cannot be attached.")
                continue
        elif parsed.document_ref:
            ref_key = _normalise_header(parsed.document_ref)
            if _valid_uuid(parsed.document_ref):
                asset = FileAsset.objects.filter(pk=parsed.document_ref).first()
                if asset is not None and asset.tenant_id != tenant.id:
                    _validation_error(result, parsed.sheet_name, row_label, "Document Ref", "Document Ref points to a file asset from another institution and cannot be attached.")
                    continue
            existing = _asset_for_document_ref(tenant, parsed.document_ref)
            if ref_key not in upload_document_refs and parsed.document_ref not in upload_asset_ids and existing is None:
                _validation_error(result, parsed.sheet_name, row_label, "Document Ref", "Referenced document was not found in this workbook or this institution's document library.")
                continue
        valid_rows.append(parsed)
    result.disclosure_attachment_rows = valid_rows


def _add_document_disclosure_duplicate_warnings(result) -> None:
    seen_categories = set()
    for parsed in result.document_category_rows:
        key = _normalise_header(parsed.category_key)
        if key in seen_categories:
            result.warnings.append({"sheet": parsed.sheet_name, "row": _row_label(parsed), "reason": f"Category key appears more than once and will update the same category: {parsed.category_key}."})
        else:
            seen_categories.add(key)

    seen_documents = set()
    for parsed in result.document_rows:
        key = parsed.file_asset_id or parsed.document_ref or parsed.original_filename
        key = _normalise_header(key)
        if key in seen_documents:
            result.warnings.append({"sheet": parsed.sheet_name, "row": _row_label(parsed), "reason": "Document reference appears more than once and may update the same document asset."})
        else:
            seen_documents.add(key)

    seen_attachments = set()
    for parsed in result.disclosure_attachment_rows:
        key = (_normalise_header(parsed.disclosure_code), parsed.file_asset_id or _normalise_header(parsed.document_ref))
        if key in seen_attachments:
            result.warnings.append({"sheet": parsed.sheet_name, "row": _row_label(parsed), "reason": "Disclosure attachment appears more than once and will update the same mapping."})
        else:
            seen_attachments.add(key)


def _upsert_document_category(tenant, parsed: ParsedDocumentCategoryRow):
    defaults = {
        "name": parsed.category_name,
        "description": parsed.fields.get("description", ""),
        "audience": _document_category_audience(parsed.fields.get("audience", "")),
        "public_by_default": _parse_bool(parsed.fields.get("public_by_default", ""), default=False),
        "sequence": _int_or_zero(parsed.fields.get("sequence", "")),
        "is_active": _parse_bool(parsed.fields.get("is_active", ""), default=True),
    }
    return DocumentCategory.objects.update_or_create(tenant=tenant, key=_category_key(parsed.category_key), defaults=defaults)


def _upsert_document_asset(tenant, parsed: ParsedDocumentRow, *, actor=None):
    asset = _asset_for_document_row(tenant, parsed)
    created = asset is None
    if asset is None:
        asset = FileAsset(tenant=tenant, uploaded_by=actor if getattr(actor, "is_authenticated", False) else None)

    category = _category_for_document_row(tenant, parsed)
    metadata = dict(asset.metadata or {})
    metadata.update(_document_metadata(parsed))
    asset.category = category
    asset.original_filename = parsed.original_filename or asset.original_filename
    asset.mime_type = parsed.fields.get("mime_type", "") or asset.mime_type
    if parsed.fields.get("size_bytes"):
        asset.size_bytes = _int_or_zero(parsed.fields.get("size_bytes", ""))
    elif created:
        asset.size_bytes = 0
    if parsed.fields.get("visibility"):
        asset.visibility = _file_visibility(parsed.fields.get("visibility", ""))
    elif created:
        asset.visibility = FileAsset.Visibility.TENANT_PRIVATE
    asset.checksum = parsed.fields.get("checksum", "") or asset.checksum
    asset.metadata = metadata
    asset.save()
    return asset, created


def _upsert_disclosure_item_and_draft(tenant, parsed: ParsedDisclosureItemRow, *, actor=None):
    definition = _definition_for_code(parsed.disclosure_code)
    item, created = TenantDisclosureItem.objects.get_or_create(tenant=tenant, definition=definition)
    version = None
    version_created = False
    applicability = _disclosure_applicability(parsed.fields.get("applicability_status", ""))
    status = _safe_disclosure_import_status(parsed.fields.get("status", ""))

    if applicability == TenantDisclosureItem.Applicability.NOT_APPLICABLE or status == TenantDisclosureItem.Status.NOT_APPLICABLE:
        item.applicability_status = TenantDisclosureItem.Applicability.NOT_APPLICABLE
        item.status = TenantDisclosureItem.Status.NOT_APPLICABLE
        item.not_applicable_reason = parsed.fields.get("not_applicable_reason", "")
        item.last_reviewed_at = timezone.now()
        item.save(update_fields=["applicability_status", "status", "not_applicable_reason", "last_reviewed_at", "updated_at"])
        return item, created, version, version_created

    item.applicability_status = applicability
    if item.status in {TenantDisclosureItem.Status.NOT_STARTED, TenantDisclosureItem.Status.CHANGES_REQUESTED, TenantDisclosureItem.Status.EXPIRED}:
        item.status = status or TenantDisclosureItem.Status.DRAFT
    item.not_applicable_reason = ""
    item.save(update_fields=["applicability_status", "status", "not_applicable_reason", "updated_at"])

    if _row_has_version_content(parsed):
        version = item.versions.filter(status=TenantDisclosureVersion.Status.DRAFT).first()
        if version is None:
            latest = item.versions.first()
            version = TenantDisclosureVersion(item=item, tenant=tenant, version_number=(latest.version_number + 1) if latest else 1)
            version_created = True
        if parsed.fields.get("title"):
            version.title = parsed.fields["title"]
        if "content_body" in parsed.fields:
            version.content_body = parsed.fields.get("content_body", "")
        if "structured_data_json" in parsed.fields:
            version.structured_data = _parse_json_value(parsed.fields.get("structured_data_json", ""), default={}) or {}
        if "external_links_json" in parsed.fields:
            version.external_links = _parse_json_value(parsed.fields.get("external_links_json", ""), default=[]) or []
        if "change_summary" in parsed.fields:
            version.change_summary = parsed.fields.get("change_summary", "")
        version.status = TenantDisclosureVersion.Status.DRAFT
        version.submitted_by = actor if getattr(actor, "is_authenticated", False) else None
        version.save()
    return item, created, version, version_created


def _upsert_disclosure_attachment(tenant, parsed: ParsedDisclosureAttachmentRow, *, actor=None):
    definition = _definition_for_code(parsed.disclosure_code)
    item, item_created = TenantDisclosureItem.objects.get_or_create(tenant=tenant, definition=definition)
    version = item.versions.filter(status=TenantDisclosureVersion.Status.DRAFT).first()
    version_created = False
    if version is None:
        latest = item.versions.first()
        version = TenantDisclosureVersion.objects.create(
            item=item,
            tenant=tenant,
            version_number=(latest.version_number + 1) if latest else 1,
            title=definition.title,
            status=TenantDisclosureVersion.Status.DRAFT,
            submitted_by=actor if getattr(actor, "is_authenticated", False) else None,
        )
        version_created = True
        if item.status in {TenantDisclosureItem.Status.NOT_STARTED, TenantDisclosureItem.Status.CHANGES_REQUESTED, TenantDisclosureItem.Status.EXPIRED}:
            item.status = TenantDisclosureItem.Status.DRAFT
            item.save(update_fields=["status", "updated_at"])
    asset = _asset_for_attachment_row(tenant, parsed)
    is_primary = _parse_bool(parsed.fields.get("is_primary", ""), default=False)
    if is_primary:
        TenantDisclosureDocument.objects.filter(tenant=tenant, version=version).update(is_primary=False)
    attachment, created = TenantDisclosureDocument.objects.update_or_create(
        tenant=tenant,
        version=version,
        file_asset=asset,
        defaults={"document_label": parsed.fields.get("document_label", ""), "is_primary": is_primary},
    )
    return attachment, created, item, item_created, version, version_created


def _asset_for_document_row(tenant, parsed: ParsedDocumentRow):
    if parsed.file_asset_id:
        return FileAsset.objects.filter(tenant=tenant, pk=parsed.file_asset_id).first()
    if parsed.document_ref:
        asset = _asset_for_document_ref(tenant, parsed.document_ref)
        if asset:
            return asset
    if parsed.original_filename:
        qs = FileAsset.objects.filter(tenant=tenant, original_filename__iexact=parsed.original_filename)
        category = _category_for_document_row(tenant, parsed)
        if category:
            qs = qs.filter(category=category)
        return qs.first()
    return None


def _asset_for_attachment_row(tenant, parsed: ParsedDisclosureAttachmentRow):
    if parsed.file_asset_id:
        return FileAsset.objects.filter(tenant=tenant, pk=parsed.file_asset_id).first()
    if _valid_uuid(parsed.document_ref):
        asset = FileAsset.objects.filter(tenant=tenant, pk=parsed.document_ref).first()
        if asset:
            return asset
    return _asset_for_document_ref(tenant, parsed.document_ref)


def _asset_for_document_ref(tenant, ref: str):
    ref = _clean(ref)
    if not ref:
        return None
    asset = FileAsset.objects.filter(tenant=tenant, metadata__import_ref=ref).first()
    if asset is not None:
        return asset
    if _valid_uuid(ref):
        asset = FileAsset.objects.filter(tenant=tenant, pk=ref).first()
        if asset is not None:
            return asset
    return FileAsset.objects.filter(tenant=tenant, original_filename__iexact=ref).first()


def _existing_disclosure_attachment(tenant, parsed: ParsedDisclosureAttachmentRow):
    definition = _definition_for_code(parsed.disclosure_code)
    asset = _asset_for_attachment_row(tenant, parsed)
    if not definition or not asset:
        return None
    return TenantDisclosureDocument.objects.filter(tenant=tenant, version__item__definition=definition, file_asset=asset).first()


def _category_for_document_row(tenant, parsed: ParsedDocumentRow):
    category_id = parsed.fields.get("category_id", "")
    if category_id and _valid_uuid(category_id):
        category = DocumentCategory.objects.filter(tenant=tenant, pk=category_id).first()
        if category:
            return category
    category_key = parsed.fields.get("category_key", "")
    if category_key:
        return DocumentCategory.objects.filter(tenant=tenant, key__iexact=category_key).first()
    return None


def _document_metadata(parsed: ParsedDocumentRow) -> dict[str, Any]:
    metadata = _parse_json_value(parsed.fields.get("metadata_json", ""), default={}) or {}
    if parsed.document_ref:
        metadata["import_ref"] = parsed.document_ref
    if parsed.fields.get("document_title"):
        metadata["title"] = parsed.fields["document_title"]
    if parsed.fields.get("description"):
        metadata["description"] = parsed.fields["description"]
    if parsed.fields.get("tags"):
        metadata["tags"] = [item.strip() for item in parsed.fields["tags"].replace(";", ",").split(",") if item.strip()]
    metadata["source"] = "master_data_xlsx"
    return metadata


def _definition_for_code(code: str):
    return DisclosureItemDefinition.objects.filter(code__iexact=_clean(code)).first()


def _row_has_version_content(parsed: ParsedDisclosureItemRow) -> bool:
    return any(_clean(parsed.fields.get(key)) for key in ["title", "content_body", "structured_data_json", "external_links_json", "change_summary"])


def _append_or_skip(result, parsed, errors: list[dict[str, str]], reason: str, attr_name: str) -> None:
    if errors:
        result.validation_errors.extend(errors)
        result.skipped_rows.append({"sheet": parsed.sheet_name, "row": _row_label(parsed), "reason": reason})
        return
    getattr(result, attr_name).append(parsed)


def _validation_error(result, sheet: str, row: str, column: str, reason: str) -> None:
    error = {"sheet": sheet, "row": row, "column": column, "reason": reason}
    result.validation_errors.append(error)
    result.skipped_rows.append(error)


def _require_headers(result, sheet_name: str, header_map: dict[str, str], required: list[tuple[str, str]]) -> None:
    seen = set(header_map.values())
    for canonical, label in required:
        if canonical not in seen:
            result.validation_errors.append({"sheet": sheet_name, "row": "header", "column": label, "reason": f"Required column is missing: {label}."})


def _append_preview(result, parsed, payload: dict[str, Any]) -> None:
    if len(result.preview_rows) >= 15:
        return
    result.preview_rows.append({"sheet": parsed.sheet_name, "row": str(parsed.row_number), **payload})


def _record_seen_headers(result, sheet_name: str, headers: list[str]) -> None:
    for header in headers:
        display = f"{sheet_name}: {header}"
        if display not in result.columns_seen:
            result.columns_seen.append(display)


def _header_map(headers: list[str], aliases: dict[str, str]) -> dict[str, str]:
    mapping = {}
    for header in headers:
        canonical = aliases.get(_normalise_header(header))
        if canonical:
            mapping[header] = canonical
    return mapping


def _document_category_audience(value: str) -> str:
    value = _normalise_header(value).replace("administration", "admin")
    mapping = {
        "public": DocumentCategory.Audience.PUBLIC,
        "student": DocumentCategory.Audience.STUDENT,
        "students": DocumentCategory.Audience.STUDENT,
        "faculty": DocumentCategory.Audience.FACULTY,
        "staff": DocumentCategory.Audience.STAFF,
        "admin": DocumentCategory.Audience.ADMIN,
        "compliance": DocumentCategory.Audience.COMPLIANCE,
        "ugc": DocumentCategory.Audience.COMPLIANCE,
        "": DocumentCategory.Audience.PUBLIC,
    }
    return mapping.get(value, value)


def _file_visibility(value: str) -> str:
    value = _normalise_header(value)
    mapping = {
        "public": FileAsset.Visibility.PUBLIC,
        "yes": FileAsset.Visibility.PUBLIC,
        "private": FileAsset.Visibility.TENANT_PRIVATE,
        "tenant private": FileAsset.Visibility.TENANT_PRIVATE,
        "tenant_private": FileAsset.Visibility.TENANT_PRIVATE,
        "institution private": FileAsset.Visibility.TENANT_PRIVATE,
        "restricted": FileAsset.Visibility.RESTRICTED,
        "": FileAsset.Visibility.TENANT_PRIVATE,
    }
    return mapping.get(value, value)


def _safe_disclosure_import_status(value: str) -> str | None:
    value = _normalise_header(value)
    mapping = {
        "not started": TenantDisclosureItem.Status.NOT_STARTED,
        "not_started": TenantDisclosureItem.Status.NOT_STARTED,
        "draft": TenantDisclosureItem.Status.DRAFT,
        "changes requested": TenantDisclosureItem.Status.CHANGES_REQUESTED,
        "changes_requested": TenantDisclosureItem.Status.CHANGES_REQUESTED,
        "not applicable": TenantDisclosureItem.Status.NOT_APPLICABLE,
        "not_applicable": TenantDisclosureItem.Status.NOT_APPLICABLE,
        "na": TenantDisclosureItem.Status.NOT_APPLICABLE,
        "": TenantDisclosureItem.Status.DRAFT,
    }
    return mapping.get(value)


def _disclosure_applicability(value: str) -> str:
    value = _normalise_header(value)
    mapping = {
        "applicable": TenantDisclosureItem.Applicability.APPLICABLE,
        "not applicable": TenantDisclosureItem.Applicability.NOT_APPLICABLE,
        "not_applicable": TenantDisclosureItem.Applicability.NOT_APPLICABLE,
        "na": TenantDisclosureItem.Applicability.NOT_APPLICABLE,
        "pending decision": TenantDisclosureItem.Applicability.PENDING_DECISION,
        "pending_decision": TenantDisclosureItem.Applicability.PENDING_DECISION,
        "": TenantDisclosureItem.Applicability.APPLICABLE,
    }
    return mapping.get(value, value)


def _category_key(value: str) -> str:
    return (slugify(value) or "document-category")[:80]


def _parse_json_value(value: str, *, default):
    value = _clean(value)
    if not value:
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return None


def _parse_bool(value: str, *, default=False):
    value = _normalise_header(value)
    if value in {"yes", "y", "true", "1", "active", "public"}:
        return True
    if value in {"no", "n", "false", "0", "inactive", "private"}:
        return False
    if value == "":
        return default
    return None


def _yes_no(value: bool) -> str:
    return "Yes" if value else "No"


def _tags_to_text(tags) -> str:
    if isinstance(tags, list):
        return "; ".join(str(item) for item in tags)
    return str(tags or "")


def _int_or_zero(value: str) -> int:
    try:
        return max(0, int(Decimal(value)))
    except (InvalidOperation, ValueError, TypeError):
        return 0


def _is_non_negative_integer(value: str) -> bool:
    try:
        return int(Decimal(value)) >= 0
    except (InvalidOperation, ValueError, TypeError):
        return False


def _valid_uuid(value: str) -> bool:
    try:
        UUID(str(value))
        return True
    except (TypeError, ValueError):
        return False


def _row_label(parsed) -> str:
    return str(parsed.row_number)


def _clean(value) -> str:
    return str(value or "").strip()


def _normalise_header(header: str) -> str:
    return " ".join(str(header or "").strip().lower().replace("_", " ").replace("-", " ").split())
