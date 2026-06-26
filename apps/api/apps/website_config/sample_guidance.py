"""Read-only guidance for tenants generated from L6 demo blueprints.

The functions in this module only inspect existing tenant content. They do not
seed data and must remain safe for GET/dashboard endpoints.
"""

from __future__ import annotations

from typing import Any

from apps.documents.models import FileAsset
from apps.public_site.models import ContactDirectoryEntry, GalleryAlbum, Notice, PublicNavigationItem, PublicPage
from apps.tenants.models import Tenant

from .models import FooterLink, HomepageSection, PublicQuickLink, WebsiteConfig
from .demo_blueprints import DEMO_WEBSITE_BLUEPRINTS, get_demo_blueprint
from .services import website_config_or_defaults

SAMPLE_SOURCE = "l6_demo_blueprint"
SAMPLE_UNEDITED = "sample_unedited"
SAMPLE_REVIEWED = "reviewed_or_replaced"


def sample_content_metadata_payload(*, blueprint_key: str, editable_scope: list[str] | tuple[str, ...], expected_counts: dict[str, int]) -> dict[str, Any]:
    return {
        "source": SAMPLE_SOURCE,
        "blueprint_key": blueprint_key,
        "status": SAMPLE_UNEDITED,
        "editable_scope": list(editable_scope),
        "expected_counts": expected_counts,
        "message": "This tenant was started from a complete sample website. Replace sample pages, notices, documents, gallery images, contacts, admissions information and disclosures before public launch.",
    }


def sample_website_guidance(tenant: Tenant) -> dict[str, Any]:
    """Return post-apply sample-site guidance for the master admin.

    This is deliberately read-only. It uses WebsiteConfig.sample_content_metadata
    and explicit sample markers on generated website records.
    """

    config = website_config_or_defaults(tenant)
    metadata = _safe_dict(getattr(config, "sample_content_metadata", {}))
    is_sample_site = metadata.get("source") == SAMPLE_SOURCE
    blueprint_key = str(metadata.get("blueprint_key") or "")
    blueprint = DEMO_WEBSITE_BLUEPRINTS.get(blueprint_key)
    if not is_sample_site or not blueprint:
        return {
            "is_sample_site": False,
            "blueprint_key": "",
            "blueprint_label": "",
            "status": "not_sample",
            "summary": "This tenant is not marked as a generated sample website.",
            "open_sample_marker_count": 0,
            "tracked_counts": {},
            "action_groups": [],
            "launch_blocking": False,
        }

    tracked_counts = _tracked_sample_counts(tenant, blueprint_key)
    action_groups = _action_groups(tenant, blueprint_key, tracked_counts)
    open_sample_marker_count = sum(group["open_count"] for group in action_groups)
    launch_blocking = open_sample_marker_count > 0
    return {
        "is_sample_site": True,
        "blueprint_key": blueprint_key,
        "blueprint_label": blueprint.label,
        "status": SAMPLE_REVIEWED if open_sample_marker_count == 0 else metadata.get("status") or SAMPLE_UNEDITED,
        "summary": "Sample website content is available for editing. Replace the sample data before public handover or launch.",
        "open_sample_marker_count": open_sample_marker_count,
        "tracked_counts": tracked_counts,
        "expected_counts": metadata.get("expected_counts") or {},
        "editable_scope": metadata.get("editable_scope") or list(blueprint.editable_scope),
        "action_groups": action_groups,
        "launch_blocking": launch_blocking,
        "note": "Counts are guidance markers only. They do not create ERP, admission workflow, payment, counselling, LMS or exam-management records.",
    }


def sample_website_acceptance(tenant: Tenant) -> dict[str, Any]:
    guidance = sample_website_guidance(tenant)
    if not guidance["is_sample_site"]:
        return {
            "tenant": tenant.slug,
            "status": "not_applicable",
            "passed": True,
            "summary": "Tenant is not marked as a sample-generated website.",
            "guidance": guidance,
        }
    passed = guidance["open_sample_marker_count"] == 0
    return {
        "tenant": tenant.slug,
        "status": "passed" if passed else "sample_review_required",
        "passed": passed,
        "summary": "All tracked sample markers have been reviewed/replaced." if passed else f"{guidance['open_sample_marker_count']} tracked sample marker(s) still need review or replacement.",
        "guidance": guidance,
    }


def _tracked_sample_counts(tenant: Tenant, blueprint_key: str) -> dict[str, int]:
    pages = PublicPage.objects.for_tenant(tenant)
    homepage_sections = HomepageSection.objects.for_tenant(tenant)
    assets = FileAsset.objects.filter(tenant=tenant)
    return {
        "sample_pages": pages.filter(structured_content__sample_blueprint_key=blueprint_key).count(),
        "unedited_sample_pages": pages.filter(structured_content__sample_blueprint_key=blueprint_key, structured_content__sample_content_status=SAMPLE_UNEDITED).count(),
        "sample_homepage_sections": homepage_sections.filter(layout__sample_blueprint_key=blueprint_key).count(),
        "unedited_homepage_sections": homepage_sections.filter(content__sample_content_status=SAMPLE_UNEDITED).count(),
        "sample_documents": assets.filter(metadata__sample_blueprint_key=blueprint_key, metadata__sample_document_key__isnull=False).count(),
        "unedited_sample_documents": assets.filter(metadata__sample_blueprint_key=blueprint_key, metadata__sample_document_key__isnull=False, metadata__sample_content_status=SAMPLE_UNEDITED).count(),
        "sample_gallery_assets": assets.filter(metadata__sample_blueprint_key=blueprint_key, metadata__sample_gallery_image_key__isnull=False).count(),
        "unedited_gallery_assets": assets.filter(metadata__sample_blueprint_key=blueprint_key, metadata__sample_gallery_image_key__isnull=False, metadata__sample_content_status=SAMPLE_UNEDITED).count(),
        "sample_navigation_items": PublicNavigationItem.objects.for_tenant(tenant).filter(permission_visibility=f"sample:{blueprint_key}").count(),
        "sample_quick_links": PublicQuickLink.objects.for_tenant(tenant).count(),
        "sample_footer_links": FooterLink.objects.for_tenant(tenant).filter(url__contains=f"/{tenant.slug}/").count(),
        "published_notices": Notice.objects.for_tenant(tenant).filter(status="published").count(),
        "published_gallery_albums": GalleryAlbum.objects.for_tenant(tenant).filter(status="published").count(),
        "contact_entries": ContactDirectoryEntry.objects.for_tenant(tenant).count(),
    }


def _action_groups(tenant: Tenant, blueprint_key: str, counts: dict[str, int]) -> list[dict[str, Any]]:
    return [
        {
            "key": "pages",
            "title": "Replace sample page text",
            "detail": "Open generated pages and replace sample institutional text, authority messages, academic descriptions and admissions information.",
            "action_url": "/dashboard/website/pages",
            "open_count": counts.get("unedited_sample_pages", 0),
            "total_count": counts.get("sample_pages", 0),
            "examples": _sample_page_examples(tenant, blueprint_key),
        },
        {
            "key": "homepage_sections",
            "title": "Review homepage sections",
            "detail": "Update hero, statistics, authority message, quick-link and gallery sections so the homepage reflects the real institution.",
            "action_url": "/dashboard/website/homepage/sections",
            "open_count": counts.get("unedited_homepage_sections", 0),
            "total_count": counts.get("sample_homepage_sections", 0),
            "examples": _sample_homepage_examples(tenant),
        },
        {
            "key": "documents",
            "title": "Replace sample documents",
            "detail": "Upload real prospectus, fee structure, annual report, IQAC and statutory documents in place of generated placeholder PDFs.",
            "action_url": "/dashboard/documents",
            "open_count": counts.get("unedited_sample_documents", 0),
            "total_count": counts.get("sample_documents", 0),
            "examples": _sample_document_examples(tenant, blueprint_key),
        },
        {
            "key": "gallery",
            "title": "Replace sample gallery images",
            "detail": "Replace generated SVG placeholders with real campus, event, laboratory and facility photographs with alt text.",
            "action_url": "/dashboard/gallery",
            "open_count": counts.get("unedited_gallery_assets", 0),
            "total_count": counts.get("sample_gallery_assets", 0),
            "examples": _sample_gallery_examples(tenant, blueprint_key),
        },
        {
            "key": "notices_contacts_disclosures",
            "title": "Verify notices, contacts and disclosures",
            "detail": "Check public notices, contact directory, admissions information and disclosures manually before handover. These rows are guidance-only and do not keep the automatic sample-marker count open.",
            "action_url": "/dashboard/public-content",
            "open_count": 0,
            "total_count": counts.get("published_notices", 0) + counts.get("contact_entries", 0),
            "examples": ["Admission notice", "Registrar/PIO contact", "UGC self-disclosure rows"],
        },
    ]


def _sample_page_examples(tenant: Tenant, blueprint_key: str) -> list[str]:
    return list(
        PublicPage.objects.for_tenant(tenant)
        .filter(structured_content__sample_blueprint_key=blueprint_key)
        .order_by("slug")
        .values_list("title", flat=True)[:5]
    )


def _sample_homepage_examples(tenant: Tenant) -> list[str]:
    return list(
        HomepageSection.objects.for_tenant(tenant)
        .filter(content__sample_content_status=SAMPLE_UNEDITED)
        .order_by("sequence")
        .values_list("title", flat=True)[:5]
    )


def _sample_document_examples(tenant: Tenant, blueprint_key: str) -> list[str]:
    return list(
        FileAsset.objects.filter(tenant=tenant, metadata__sample_blueprint_key=blueprint_key, metadata__sample_document_key__isnull=False)
        .order_by("original_filename")
        .values_list("original_filename", flat=True)[:5]
    )


def _sample_gallery_examples(tenant: Tenant, blueprint_key: str) -> list[str]:
    return list(
        FileAsset.objects.filter(tenant=tenant, metadata__sample_blueprint_key=blueprint_key, metadata__sample_gallery_image_key__isnull=False)
        .order_by("original_filename")
        .values_list("original_filename", flat=True)[:5]
    )


def _safe_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _actor_label(actor: Any) -> str:
    if actor is None:
        return "system"
    return str(getattr(actor, "email", "") or getattr(actor, "full_name", "") or getattr(actor, "id", "") or "user")


def _review_marker_payload(actor: Any = None, *, reason: str = "") -> dict[str, Any]:
    from django.utils import timezone

    return {
        "sample_content_status": SAMPLE_REVIEWED,
        "sample_reviewed_at": timezone.now().isoformat(),
        "sample_reviewed_by": _actor_label(actor),
        "sample_review_note": reason or "Reviewed or replaced by tenant admin.",
    }


def _mark_json_reviewed(value: Any, actor: Any = None, *, reason: str = "") -> tuple[Any, bool]:
    if not isinstance(value, dict):
        return value, False
    if value.get("sample_content_status") != SAMPLE_UNEDITED:
        return value, False
    updated = {**value, **_review_marker_payload(actor, reason=reason)}
    return updated, True


def mark_public_page_sample_reviewed(page: PublicPage, actor: Any = None, *, reason: str = "") -> bool:
    """Mark one generated sample page as reviewed/replaced after an explicit write."""

    updated_structured, changed = _mark_json_reviewed(page.structured_content, actor, reason=reason or "Sample page edited or reviewed.")
    if not changed:
        return False
    page.structured_content = updated_structured
    page.save(update_fields=["structured_content", "updated_at"])
    refresh_sample_content_metadata_status(page.tenant)
    return True


def mark_homepage_section_sample_reviewed(section: HomepageSection, actor: Any = None, *, reason: str = "") -> bool:
    """Mark one generated homepage section as reviewed/replaced after an explicit write."""

    updated_content, changed = _mark_json_reviewed(section.content, actor, reason=reason or "Sample homepage section edited or reviewed.")
    if not changed:
        return False
    section.content = updated_content
    section.save(update_fields=["content", "updated_at"])
    refresh_sample_content_metadata_status(section.tenant)
    return True


def mark_file_asset_sample_reviewed(asset: FileAsset, actor: Any = None, *, reason: str = "") -> bool:
    """Mark one generated sample document/gallery asset as reviewed or replaced."""

    updated_metadata, changed = _mark_json_reviewed(asset.metadata, actor, reason=reason or "Sample file asset reviewed or replaced.")
    if not changed:
        return False
    asset.metadata = updated_metadata
    asset.save(update_fields=["metadata", "updated_at"])
    if asset.tenant_id:
        refresh_sample_content_metadata_status(asset.tenant)
    return True


def mark_sample_content_group_reviewed(
    tenant: Tenant,
    *,
    group_key: str,
    actor: Any = None,
    reason: str = "",
    item_ids: list[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Explicitly mark generated sample content as reviewed for a tenant.

    This is a write-side helper used by POST endpoints/commands only. It does
    not create content and does not touch non-sample rows.
    """

    metadata = _safe_dict(getattr(website_config_or_defaults(tenant), "sample_content_metadata", {}))
    blueprint_key = str(metadata.get("blueprint_key") or "")
    if metadata.get("source") != SAMPLE_SOURCE or not blueprint_key:
        return {
            "tenant": tenant.slug,
            "group_key": group_key,
            "updated": {"pages": 0, "homepage_sections": 0, "documents": 0, "gallery": 0},
            "detail": "Tenant is not marked as a generated sample website.",
            "acceptance": sample_website_acceptance(tenant),
        }

    requested = (group_key or "").strip().lower()
    if requested not in {"pages", "homepage_sections", "documents", "gallery", "all"}:
        raise ValueError("group_key must be one of: pages, homepage_sections, documents, gallery, all")

    id_set = {str(value) for value in (item_ids or []) if str(value).strip()}
    updated = {"pages": 0, "homepage_sections": 0, "documents": 0, "gallery": 0}
    note = reason or "Sample content reviewed by tenant admin."

    if requested in {"pages", "all"}:
        qs = PublicPage.objects.for_tenant(tenant).filter(
            structured_content__sample_blueprint_key=blueprint_key,
            structured_content__sample_content_status=SAMPLE_UNEDITED,
        )
        if id_set:
            qs = qs.filter(id__in=id_set)
        for page in qs:
            if mark_public_page_sample_reviewed(page, actor, reason=note):
                updated["pages"] += 1

    if requested in {"homepage_sections", "all"}:
        qs = HomepageSection.objects.for_tenant(tenant).filter(
            layout__sample_blueprint_key=blueprint_key,
            content__sample_content_status=SAMPLE_UNEDITED,
        )
        if id_set:
            qs = qs.filter(id__in=id_set)
        for section in qs:
            if mark_homepage_section_sample_reviewed(section, actor, reason=note):
                updated["homepage_sections"] += 1

    if requested in {"documents", "all"}:
        qs = FileAsset.objects.filter(
            tenant=tenant,
            metadata__sample_blueprint_key=blueprint_key,
            metadata__sample_document_key__isnull=False,
            metadata__sample_content_status=SAMPLE_UNEDITED,
        )
        if id_set:
            qs = qs.filter(id__in=id_set)
        for asset in qs:
            if mark_file_asset_sample_reviewed(asset, actor, reason=note):
                updated["documents"] += 1

    if requested in {"gallery", "all"}:
        qs = FileAsset.objects.filter(
            tenant=tenant,
            metadata__sample_blueprint_key=blueprint_key,
            metadata__sample_gallery_image_key__isnull=False,
            metadata__sample_content_status=SAMPLE_UNEDITED,
        )
        if id_set:
            qs = qs.filter(id__in=id_set)
        for asset in qs:
            if mark_file_asset_sample_reviewed(asset, actor, reason=note):
                updated["gallery"] += 1

    acceptance = refresh_sample_content_metadata_status(tenant)
    return {
        "tenant": tenant.slug,
        "group_key": requested,
        "updated": updated,
        "detail": "Sample markers reviewed. Replace actual public-facing text/files before final institutional handover.",
        "acceptance": acceptance,
    }


def refresh_sample_content_metadata_status(tenant: Tenant) -> dict[str, Any]:
    """Refresh WebsiteConfig sample status after sample markers are cleared."""

    config = website_config_or_defaults(tenant)
    metadata = _safe_dict(getattr(config, "sample_content_metadata", {}))
    if metadata.get("source") != SAMPLE_SOURCE:
        return sample_website_acceptance(tenant)
    guidance = sample_website_guidance(tenant)
    new_status = SAMPLE_REVIEWED if guidance.get("open_sample_marker_count", 0) == 0 else SAMPLE_UNEDITED
    if metadata.get("status") != new_status:
        config.sample_content_metadata = {**metadata, "status": new_status}
        config.save(update_fields=["sample_content_metadata", "updated_at"])
    return sample_website_acceptance(tenant)


__all__ = [
    "SAMPLE_SOURCE",
    "SAMPLE_UNEDITED",
    "SAMPLE_REVIEWED",
    "sample_content_metadata_payload",
    "sample_website_guidance",
    "sample_website_acceptance",
    "mark_public_page_sample_reviewed",
    "mark_homepage_section_sample_reviewed",
    "mark_file_asset_sample_reviewed",
    "mark_sample_content_group_reviewed",
    "refresh_sample_content_metadata_status",
]
