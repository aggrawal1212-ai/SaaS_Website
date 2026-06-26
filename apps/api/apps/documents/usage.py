"""Document/media usage impact helpers for archive/delete guardrails."""
from __future__ import annotations

from typing import Any

from django.db.models import Q

from .models import FileAsset


def asset_usage_details(asset: FileAsset) -> list[dict[str, Any]]:
    """Return concrete tenant-scoped references to an asset.

    The frontend uses this before archive/delete so a Master Admin can see why a
    file cannot be safely removed. The implementation imports models lazily to
    avoid startup cycles across website builder modules.
    """
    usage: list[dict[str, Any]] = []

    from apps.academics.models import AcademicCalendar
    from apps.disclosures.models import TenantDisclosureDocument
    from apps.people.models import PeopleProfile
    from apps.public_site.models import GalleryImage, Notice, PublicNavigationItem, PublicPage
    from apps.tenants.models import TenantTheme
    from apps.website_config.models import FooterLink, HomepageSection, ReusableContentBlock

    for theme in TenantTheme.objects.filter(logo_file=asset).select_related("tenant")[:20]:
        usage.append({"type": "branding", "label": "Website logo", "object_id": str(theme.id), "blocking_delete": True, "blocking_archive": True})
    for theme in TenantTheme.objects.filter(favicon_file=asset).select_related("tenant")[:20]:
        usage.append({"type": "branding", "label": "Website favicon", "object_id": str(theme.id), "blocking_delete": True, "blocking_archive": True})
    for row in AcademicCalendar.objects.filter(file_asset=asset)[:20]:
        usage.append({"type": "academics", "label": getattr(row, "title", "Academic calendar"), "object_id": str(row.id), "blocking_delete": True, "blocking_archive": True})
    for row in PeopleProfile.objects.filter(photo_file=asset)[:20]:
        usage.append({"type": "people", "label": getattr(row, "display_name", "Faculty/staff profile photo"), "object_id": str(row.id), "blocking_delete": True, "blocking_archive": True})
    for row in Notice.objects.filter(file_asset=asset)[:20]:
        usage.append({"type": "notice", "label": row.title, "object_id": str(row.id), "blocking_delete": True, "blocking_archive": True})
    for row in GalleryImage.objects.filter(file_asset=asset).select_related("album")[:20]:
        album_title = getattr(row.album, "title", "Gallery")
        label = row.caption or f"Gallery image in {album_title}"
        usage.append({"type": "gallery", "label": label, "object_id": str(row.id), "blocking_delete": True, "blocking_archive": True})
    for row in PublicNavigationItem.objects.filter(document=asset)[:20]:
        usage.append({"type": "navigation", "label": row.label, "object_id": str(row.id), "blocking_delete": True, "blocking_archive": True})
    for row in FooterLink.objects.filter(document=asset)[:20]:
        usage.append({"type": "footer", "label": row.label, "object_id": str(row.id), "blocking_delete": True, "blocking_archive": True})
    for row in TenantDisclosureDocument.objects.filter(file_asset=asset).select_related("version__item")[:20]:
        item = getattr(getattr(row, "version", None), "item", None)
        disclosure_label = row.document_label or getattr(item, "title", "UGC disclosure attachment")
        usage.append({"type": "compliance", "label": disclosure_label, "object_id": str(row.id), "blocking_delete": True, "blocking_archive": True})

    # Website-builder sections and structured pages can embed selected media/document IDs in JSON blocks.
    asset_id = str(asset.id)
    for row in HomepageSection.objects.filter(tenant=asset.tenant).filter(
        Q(content__icontains=asset_id) | Q(layout__icontains=asset_id) | Q(source_query__icontains=asset_id)
    )[:20]:
        usage.append({"type": "homepage", "label": row.title or row.section_key, "object_id": str(row.id), "blocking_delete": True, "blocking_archive": True})
    for row in ReusableContentBlock.objects.filter(tenant=asset.tenant).filter(Q(linked_assets=asset) | Q(content__icontains=asset_id) | Q(style__icontains=asset_id)).distinct()[:20]:
        usage.append({"type": "content_block", "label": row.title, "object_id": str(row.id), "blocking_delete": True, "blocking_archive": True})
    for row in PublicPage.objects.filter(tenant=asset.tenant).filter(
        Q(structured_content__icontains=asset_id) | Q(layout__icontains=asset_id) | Q(content_body__icontains=asset_id)
    )[:20]:
        usage.append({"type": "page", "label": row.title, "object_id": str(row.id), "blocking_delete": True, "blocking_archive": True})
    return usage


def asset_usage_payload(asset: FileAsset) -> dict[str, Any]:
    usage = asset_usage_details(asset)
    blocking_delete = [item for item in usage if item.get("blocking_delete")]
    blocking_archive = [item for item in usage if item.get("blocking_archive")]
    return {
        "asset_id": str(asset.id),
        "original_filename": asset.original_filename,
        "usage_count": len(usage),
        "usage": usage,
        "can_delete": not blocking_delete,
        "can_archive": not blocking_archive,
        "warnings": [
            "This file is currently referenced by public or administrative content. Remove those references before archive/delete."
        ] if usage else [],
    }
