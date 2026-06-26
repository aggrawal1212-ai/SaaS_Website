from __future__ import annotations

from collections import Counter
from typing import Any

from django.db.models import Count, Q
from rest_framework.exceptions import ValidationError

from .lifecycle import upload_policy_payload
from .storage_urls import storage_url_policy_payload
from .derivatives import derivative_worker_policy
from .jobs import media_job_policy_payload
from .models import DocumentCategory, FileAsset


RECOMMENDED_CATEGORIES = [
    {
        "key": "branding-assets",
        "name": "Branding assets",
        "description": "Logo, favicon, emblem, header images, and brand graphics.",
        "audience": DocumentCategory.Audience.PUBLIC,
        "public_by_default": True,
        "sequence": 10,
    },
    {
        "key": "homepage-banners",
        "name": "Homepage banners",
        "description": "Hero slider images and homepage promotional images.",
        "audience": DocumentCategory.Audience.PUBLIC,
        "public_by_default": True,
        "sequence": 20,
    },
    {
        "key": "gallery-images",
        "name": "Gallery images",
        "description": "Campus, events, facilities, and activity photographs.",
        "audience": DocumentCategory.Audience.PUBLIC,
        "public_by_default": True,
        "sequence": 30,
    },
    {
        "key": "ugc-disclosures",
        "name": "UGC public disclosures",
        "description": "Documents required for public self-disclosure and regulatory transparency.",
        "audience": DocumentCategory.Audience.COMPLIANCE,
        "public_by_default": True,
        "sequence": 40,
    },
    {
        "key": "admissions",
        "name": "Admissions",
        "description": "Prospectus, admission notices, brochures, eligibility, and fee documents.",
        "audience": DocumentCategory.Audience.PUBLIC,
        "public_by_default": True,
        "sequence": 50,
    },
    {
        "key": "academics",
        "name": "Academics",
        "description": "Syllabus, academic calendar, programmes, timetable, ordinances, and regulations.",
        "audience": DocumentCategory.Audience.PUBLIC,
        "public_by_default": True,
        "sequence": 60,
    },
    {
        "key": "examinations",
        "name": "Examinations",
        "description": "Exam notifications, timetables, schemes, results, forms, and instructions.",
        "audience": DocumentCategory.Audience.PUBLIC,
        "public_by_default": True,
        "sequence": 70,
    },
    {
        "key": "tenders-procurement",
        "name": "Tenders and procurement",
        "description": "Tenders, quotations, corrigendum, and procurement-related documents.",
        "audience": DocumentCategory.Audience.PUBLIC,
        "public_by_default": True,
        "sequence": 80,
    },
    {
        "key": "recruitment",
        "name": "Recruitment",
        "description": "Recruitment notices, advertisements, application forms, and results.",
        "audience": DocumentCategory.Audience.PUBLIC,
        "public_by_default": True,
        "sequence": 90,
    },
    {
        "key": "policies-ordinances",
        "name": "Policies, ordinances and statutes",
        "description": "Policy documents, ordinances, statutes, acts, regulations, and manuals.",
        "audience": DocumentCategory.Audience.PUBLIC,
        "public_by_default": True,
        "sequence": 100,
    },
    {
        "key": "notices-circulars",
        "name": "Notices and circulars",
        "description": "General notices, circulars, office orders, and public announcements.",
        "audience": DocumentCategory.Audience.PUBLIC,
        "public_by_default": True,
        "sequence": 110,
    },
    {
        "key": "research-innovation",
        "name": "Research and innovation",
        "description": "Research reports, patents, MoUs, incubation, projects, and innovation files.",
        "audience": DocumentCategory.Audience.PUBLIC,
        "public_by_default": True,
        "sequence": 120,
    },
    {
        "key": "people-profiles",
        "name": "Faculty and staff profiles",
        "description": "Faculty/staff photographs, profile PDFs, CVs, and profile attachments.",
        "audience": DocumentCategory.Audience.PUBLIC,
        "public_by_default": True,
        "sequence": 130,
    },
]

ASSET_PURPOSES = [
    {
        "key": "logo",
        "label": "Logo / emblem",
        "group": "Branding",
        "description": "University/college logo used in header, footer, and public identity.",
        "category_key": "branding-assets",
        "recommended_visibility": FileAsset.Visibility.PUBLIC,
        "accept": ["image/png", "image/jpeg", "image/svg+xml", "image/webp"],
        "example_metadata": {"title": "Institution Logo", "alt_text": "Official logo", "asset_type": "logo"},
    },
    {
        "key": "favicon",
        "label": "Favicon",
        "group": "Branding",
        "description": "Small browser-tab icon for the official website.",
        "category_key": "branding-assets",
        "recommended_visibility": FileAsset.Visibility.PUBLIC,
        "accept": ["image/x-icon", "image/png", "image/svg+xml"],
        "example_metadata": {"title": "Website favicon", "alt_text": "Institution icon", "asset_type": "favicon"},
    },
    {
        "key": "hero_banner",
        "label": "Hero banner / slider image",
        "group": "Homepage",
        "description": "Homepage banner, admission campaign, campus feature, or event highlight image.",
        "category_key": "homepage-banners",
        "recommended_visibility": FileAsset.Visibility.PUBLIC,
        "accept": ["image/jpeg", "image/png", "image/webp"],
        "example_metadata": {"title": "Campus hero banner", "alt_text": "Campus view", "asset_type": "hero_banner"},
    },
    {
        "key": "gallery_image",
        "label": "Gallery image",
        "group": "Gallery",
        "description": "Image for albums, events, activities, facilities, and campus life.",
        "category_key": "gallery-images",
        "recommended_visibility": FileAsset.Visibility.PUBLIC,
        "accept": ["image/jpeg", "image/png", "image/webp"],
        "example_metadata": {"title": "Event photograph", "caption": "Event caption", "asset_type": "gallery_image"},
    },
    {
        "key": "prospectus",
        "label": "Prospectus / admission brochure",
        "group": "Admissions",
        "description": "Prospectus, admission brochure, eligibility document, or admission schedule.",
        "category_key": "admissions",
        "recommended_visibility": FileAsset.Visibility.PUBLIC,
        "accept": ["application/pdf"],
        "example_metadata": {"title": "Admission prospectus", "academic_year": "2026-27", "asset_type": "prospectus"},
    },
    {
        "key": "syllabus",
        "label": "Syllabus / curriculum",
        "group": "Academics",
        "description": "Syllabus, curriculum, programme structure, ordinance, or course document.",
        "category_key": "academics",
        "recommended_visibility": FileAsset.Visibility.PUBLIC,
        "accept": ["application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"],
        "example_metadata": {"title": "B.Sc. Physics syllabus", "programme": "B.Sc.", "asset_type": "syllabus"},
    },
    {
        "key": "academic_calendar",
        "label": "Academic calendar",
        "group": "Academics",
        "description": "Academic calendar or timetable document.",
        "category_key": "academics",
        "recommended_visibility": FileAsset.Visibility.PUBLIC,
        "accept": ["application/pdf", "text/csv", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"],
        "example_metadata": {"title": "Academic calendar", "academic_year": "2026-27", "asset_type": "academic_calendar"},
    },
    {
        "key": "exam_document",
        "label": "Examination document",
        "group": "Examinations",
        "description": "Exam timetable, notification, result file, scheme, form, or instruction document.",
        "category_key": "examinations",
        "recommended_visibility": FileAsset.Visibility.PUBLIC,
        "accept": ["application/pdf", "text/csv", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"],
        "example_metadata": {"title": "Exam timetable", "semester": "Semester III", "asset_type": "exam_document"},
    },
    {
        "key": "disclosure_document",
        "label": "UGC / compliance disclosure",
        "group": "Compliance",
        "description": "Public self-disclosure evidence, approval, audit report, NAAC/NIRF/AISHE document.",
        "category_key": "ugc-disclosures",
        "recommended_visibility": FileAsset.Visibility.PUBLIC,
        "accept": ["application/pdf", "image/png", "image/jpeg"],
        "example_metadata": {"title": "UGC disclosure document", "section": "A", "asset_type": "disclosure_document"},
    },
    {
        "key": "tender_document",
        "label": "Tender / procurement file",
        "group": "Administration",
        "description": "Tender notice, corrigendum, quotation, comparative statement, or procurement file.",
        "category_key": "tenders-procurement",
        "recommended_visibility": FileAsset.Visibility.PUBLIC,
        "accept": ["application/pdf", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"],
        "example_metadata": {"title": "Tender notice", "reference_no": "", "asset_type": "tender_document"},
    },
    {
        "key": "recruitment_document",
        "label": "Recruitment file",
        "group": "Administration",
        "description": "Recruitment advertisement, application form, eligibility criteria, or result document.",
        "category_key": "recruitment",
        "recommended_visibility": FileAsset.Visibility.PUBLIC,
        "accept": ["application/pdf"],
        "example_metadata": {"title": "Recruitment advertisement", "post": "", "asset_type": "recruitment_document"},
    },
    {
        "key": "faculty_photo",
        "label": "Faculty / staff photograph",
        "group": "People",
        "description": "Profile photograph for faculty, officers, staff, or authority pages.",
        "category_key": "people-profiles",
        "recommended_visibility": FileAsset.Visibility.PUBLIC,
        "accept": ["image/jpeg", "image/png", "image/webp"],
        "example_metadata": {"title": "Faculty profile photo", "alt_text": "Faculty photograph", "asset_type": "faculty_photo"},
    },
    {
        "key": "policy_document",
        "label": "Policy / ordinance / statute",
        "group": "Governance",
        "description": "Policy, ordinance, statute, act, regulation, manual, or procedure document.",
        "category_key": "policies-ordinances",
        "recommended_visibility": FileAsset.Visibility.PUBLIC,
        "accept": ["application/pdf"],
        "example_metadata": {"title": "Policy document", "asset_type": "policy_document"},
    },
    {
        "key": "notice_attachment",
        "label": "Notice attachment",
        "group": "Public updates",
        "description": "Attachment for notices, circulars, office orders, and announcements.",
        "category_key": "notices-circulars",
        "recommended_visibility": FileAsset.Visibility.PUBLIC,
        "accept": ["application/pdf", "image/png", "image/jpeg"],
        "example_metadata": {"title": "Notice attachment", "asset_type": "notice_attachment"},
    },
]

ASSET_PURPOSE_BY_KEY = {row["key"]: row for row in ASSET_PURPOSES}
RECOMMENDED_CATEGORY_BY_KEY = {row["key"]: row for row in RECOMMENDED_CATEGORIES}


def get_media_manager_catalog(tenant=None) -> dict[str, Any]:
    categories = []
    if tenant is not None:
        existing = {
            category.key: category
            for category in DocumentCategory.objects.filter(tenant=tenant)
        }
    else:
        existing = {}
    for row in RECOMMENDED_CATEGORIES:
        category = existing.get(row["key"])
        categories.append({
            **row,
            "exists": category is not None,
            "id": str(category.id) if category is not None else None,
            "asset_count": category.assets.count() if category is not None else 0,
        })
    return {
        "asset_purposes": ASSET_PURPOSES,
        "recommended_categories": categories,
        "visibility_options": [
            {"key": FileAsset.Visibility.PUBLIC, "label": "Public website", "description": "Visible and reusable on public pages."},
            {"key": FileAsset.Visibility.TENANT_PRIVATE, "label": "Private draft", "description": "Visible only to authenticated tenant admins."},
            {"key": FileAsset.Visibility.RESTRICTED, "label": "Restricted", "description": "Reserved for future permission-restricted use."},
        ],
        "filters": {
            "groups": sorted({row["group"] for row in ASSET_PURPOSES}),
            "image_purposes": [row["key"] for row in ASSET_PURPOSES if any(mime.startswith("image/") for mime in row["accept"])],
            "document_purposes": [row["key"] for row in ASSET_PURPOSES if "application/pdf" in row["accept"]],
        },
        "upload_policy": upload_policy_payload(),
        "storage_policy": storage_url_policy_payload(),
        "derivative_worker_policy": derivative_worker_policy(),
        "media_job_policy": media_job_policy_payload(),
    }


def ensure_recommended_categories(tenant, *, keys: list[str] | None = None) -> dict[str, int]:
    selected = set(keys or RECOMMENDED_CATEGORY_BY_KEY.keys())
    created = 0
    updated = 0
    for row in RECOMMENDED_CATEGORIES:
        if row["key"] not in selected:
            continue
        category, was_created = DocumentCategory.objects.get_or_create(
            tenant=tenant,
            key=row["key"],
            defaults={
                "name": row["name"],
                "description": row["description"],
                "audience": row["audience"],
                "public_by_default": row["public_by_default"],
                "sequence": row["sequence"],
                "is_active": True,
            },
        )
        if was_created:
            created += 1
            continue
        changed = False
        for field in ["name", "description", "audience", "public_by_default", "sequence"]:
            if getattr(category, field) != row[field]:
                setattr(category, field, row[field])
                changed = True
        if not category.is_active:
            category.is_active = True
            changed = True
        if changed:
            category.save(update_fields=["name", "description", "audience", "public_by_default", "sequence", "is_active", "updated_at"])
            updated += 1
    return {"created": created, "updated": updated}


def asset_type_from_upload(asset_type: str | None, mime_type: str | None) -> str:
    key = (asset_type or "").strip()
    if key:
        if key not in ASSET_PURPOSE_BY_KEY:
            raise ValidationError({"asset_type": "Unknown asset purpose."})
        return key
    mime = (mime_type or "").lower()
    if mime.startswith("image/"):
        return "gallery_image"
    if mime == "application/pdf":
        return "notice_attachment"
    return "notice_attachment"


def validate_asset_mime(asset_type: str, mime_type: str) -> None:
    purpose = ASSET_PURPOSE_BY_KEY.get(asset_type)
    if not purpose:
        raise ValidationError({"asset_type": "Unknown asset purpose."})
    accepted = purpose.get("accept") or []
    if not accepted or not mime_type:
        return
    if mime_type in accepted:
        return
    # Browser uploads may report SVG or spreadsheets with vendor-specific variants.
    if mime_type.startswith("image/") and any(item.startswith("image/") for item in accepted):
        return
    if "application/pdf" in accepted and mime_type == "application/octet-stream":
        return
    raise ValidationError({"file": f"This file type is not recommended for {purpose['label']}. Expected: {', '.join(accepted)}."})


def media_metadata_payload(*, asset_type: str, title: str, alt_text: str, caption: str, tags: str, context: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    metadata = dict(extra or {})
    metadata["asset_type"] = asset_type
    if title.strip():
        metadata["title"] = title.strip()
    if alt_text.strip():
        metadata["alt_text"] = alt_text.strip()
    if caption.strip():
        metadata["caption"] = caption.strip()
    if context.strip():
        metadata["usage_context"] = context.strip()
    tag_values = [item.strip() for item in tags.split(",") if item.strip()]
    if tag_values:
        metadata["tags"] = tag_values
    return metadata


def category_for_asset_type(tenant, asset_type: str, explicit_category=None):
    if explicit_category is not None:
        return explicit_category
    category_key = ASSET_PURPOSE_BY_KEY.get(asset_type, {}).get("category_key")
    if not category_key:
        return None
    ensure_recommended_categories(tenant, keys=[category_key])
    return DocumentCategory.objects.filter(tenant=tenant, key=category_key).first()


def summarize_media_assets(tenant) -> dict[str, Any]:
    queryset = FileAsset.objects.filter(tenant=tenant).select_related("category")
    total_size = 0
    purpose_counter: Counter[str] = Counter()
    group_counter: Counter[str] = Counter()
    visibility_counter: Counter[str] = Counter()
    image_count = 0
    document_count = 0
    for asset in queryset:
        total_size += asset.size_bytes or 0
        asset_type = asset.metadata.get("asset_type") or infer_asset_type(asset)
        purpose_counter[str(asset_type)] += 1
        group_counter[str(ASSET_PURPOSE_BY_KEY.get(str(asset_type), {}).get("group") or "Other")] += 1
        visibility_counter[asset.visibility] += 1
        mime = (asset.mime_type or "").lower()
        if mime.startswith("image/"):
            image_count += 1
        else:
            document_count += 1
    theme_status = _theme_asset_status(tenant)
    return {
        "total_assets": queryset.count(),
        "public_assets": visibility_counter.get(FileAsset.Visibility.PUBLIC, 0),
        "private_assets": visibility_counter.get(FileAsset.Visibility.TENANT_PRIVATE, 0),
        "restricted_assets": visibility_counter.get(FileAsset.Visibility.RESTRICTED, 0),
        "image_assets": image_count,
        "document_assets": document_count,
        "total_size_bytes": total_size,
        "by_purpose": dict(purpose_counter),
        "by_group": dict(group_counter),
        "by_visibility": dict(visibility_counter),
        "theme_assets": theme_status,
        "missing_recommended": [item for item in theme_status if not item["present"]],
    }


def infer_asset_type(asset: FileAsset) -> str:
    metadata_type = asset.metadata.get("asset_type") if isinstance(asset.metadata, dict) else None
    if isinstance(metadata_type, str) and metadata_type:
        return metadata_type
    category_key = asset.category.key if asset.category_id else ""
    mime = (asset.mime_type or "").lower()
    name = (asset.original_filename or "").lower()
    if "favicon" in name:
        return "favicon"
    if "logo" in name or "emblem" in name:
        return "logo"
    if category_key == "homepage-banners":
        return "hero_banner"
    if category_key == "gallery-images" or mime.startswith("image/"):
        return "gallery_image"
    if category_key == "admissions" or "prospectus" in name:
        return "prospectus"
    if category_key == "academics" and "calendar" in name:
        return "academic_calendar"
    if category_key == "academics" or "syllabus" in name:
        return "syllabus"
    if category_key == "examinations" or "exam" in name:
        return "exam_document"
    if category_key == "ugc-disclosures":
        return "disclosure_document"
    if category_key == "tenders-procurement" or "tender" in name:
        return "tender_document"
    if category_key == "recruitment":
        return "recruitment_document"
    return "notice_attachment"


def asset_usage_summary(asset: FileAsset) -> list[dict[str, str]]:
    usage = []
    from apps.academics.models import AcademicCalendar
    from apps.disclosures.models import TenantDisclosureDocument
    from apps.people.models import PeopleProfile
    from apps.public_site.models import GalleryImage, Notice, PublicNavigationItem
    from apps.tenants.models import TenantTheme

    if TenantTheme.objects.filter(logo_file=asset).exists():
        usage.append({"type": "branding", "label": "Website logo"})
    if TenantTheme.objects.filter(favicon_file=asset).exists():
        usage.append({"type": "branding", "label": "Website favicon"})
    if AcademicCalendar.objects.filter(file_asset=asset).exists():
        usage.append({"type": "academics", "label": "Academic calendar"})
    if PeopleProfile.objects.filter(photo_file=asset).exists():
        usage.append({"type": "people", "label": "Faculty/staff profile photo"})
    if Notice.objects.filter(file_asset=asset).exists():
        usage.append({"type": "notice", "label": "Notice attachment"})
    if GalleryImage.objects.filter(file_asset=asset).exists():
        usage.append({"type": "gallery", "label": "Gallery image"})
    if PublicNavigationItem.objects.filter(document=asset).exists():
        usage.append({"type": "navigation", "label": "Navigation document link"})
    disclosure_count = TenantDisclosureDocument.objects.filter(file_asset=asset).count()
    if disclosure_count:
        usage.append({"type": "compliance", "label": f"UGC disclosure attachment ({disclosure_count})"})
    return usage


def media_asset_extra(asset: FileAsset) -> dict[str, Any]:
    asset_type = infer_asset_type(asset)
    purpose = ASSET_PURPOSE_BY_KEY.get(asset_type, {})
    metadata = asset.metadata if isinstance(asset.metadata, dict) else {}
    return {
        "asset_type": asset_type,
        "asset_type_label": purpose.get("label") or asset_type.replace("_", " ").title(),
        "asset_group": purpose.get("group") or "Other",
        "is_image": (asset.mime_type or "").lower().startswith("image/"),
        "title": metadata.get("title") or "",
        "alt_text": metadata.get("alt_text") or "",
        "caption": metadata.get("caption") or "",
        "tags": metadata.get("tags") or [],
        "image": metadata.get("image") or {},
        "responsive": metadata.get("responsive") or {},
        "usage": asset_usage_summary(asset),
    }


def category_payload(tenant) -> list[dict[str, Any]]:
    rows = DocumentCategory.objects.filter(tenant=tenant).annotate(asset_count=Count("assets")).order_by("sequence", "name")
    return [
        {
            "id": str(row.id),
            "key": row.key,
            "name": row.name,
            "description": row.description,
            "audience": row.audience,
            "public_by_default": row.public_by_default,
            "sequence": row.sequence,
            "is_active": row.is_active,
            "asset_count": row.asset_count,
        }
        for row in rows
    ]


def _theme_asset_status(tenant):
    theme = getattr(tenant, "theme", None)
    logo = getattr(theme, "logo_file", None) if theme is not None else None
    favicon = getattr(theme, "favicon_file", None) if theme is not None else None
    return [
        {"key": "logo", "label": "Website logo", "present": logo is not None, "asset_id": str(logo.id) if logo else None},
        {"key": "favicon", "label": "Website favicon", "present": favicon is not None, "asset_id": str(favicon.id) if favicon else None},
        {
            "key": "hero_banner",
            "label": "At least one hero/banner image",
            "present": FileAsset.objects.filter(tenant=tenant, metadata__asset_type="hero_banner").exists(),
            "asset_id": None,
        },
    ]
