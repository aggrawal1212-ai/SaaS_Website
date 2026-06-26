"""Tenant-scoped public website inventory exports.

These helpers are read-only. They intentionally do not seed page-type/catalog data
because GET/export endpoints must not perform SQLite-hostile catalogue writes.
"""

from __future__ import annotations

from openpyxl import Workbook

from .models import PublicNavigationItem, PublicPage

PAGE_INVENTORY_HEADERS = [
    "Page ID",
    "Title",
    "Slug",
    "Page Type",
    "Status",
    "Published At",
    "SEO Title",
    "SEO Description",
    "Summary",
    "Navigation Links",
    "Created At",
    "Updated At",
]


def append_page_inventory_sheet(workbook: Workbook, tenant) -> None:
    """Append a tenant-scoped page inventory sheet to a workbook."""

    sheet = workbook.create_sheet("Page Inventory")
    sheet.append(PAGE_INVENTORY_HEADERS)

    navigation_counts = _navigation_counts_by_page(tenant)
    pages = PublicPage.objects.for_tenant(tenant).order_by("page_type_key", "title", "slug")
    for page in pages:
        sheet.append(
            [
                str(page.id),
                page.title,
                page.slug,
                page.page_type_key,
                page.status,
                _iso_datetime(page.published_at),
                page.seo_title,
                page.seo_description,
                page.summary,
                navigation_counts.get(str(page.id), 0),
                _iso_datetime(page.created_at),
                _iso_datetime(page.updated_at),
            ]
        )

    for index, header in enumerate(PAGE_INVENTORY_HEADERS, start=1):
        sheet.column_dimensions[sheet.cell(row=1, column=index).column_letter].width = max(
            14, min(42, len(header) + 4)
        )


def _navigation_counts_by_page(tenant) -> dict[str, int]:
    counts: dict[str, int] = {}
    for page_id in (
        PublicNavigationItem.objects.for_tenant(tenant)
        .exclude(page_id__isnull=True)
        .values_list("page_id", flat=True)
    ):
        key = str(page_id)
        counts[key] = counts.get(key, 0) + 1
    return counts


def _iso_datetime(value) -> str:
    return value.isoformat() if value else ""
