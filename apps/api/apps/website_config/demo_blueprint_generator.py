"""Apply L6 demo website blueprints as editable tenant content.

This module is intentionally write-only from explicit service/command/API call
sites.  It must not be invoked from GET/read endpoints.  It creates ordinary
website-builder records so a tenant master admin can either edit the sample site
or delete it and build a blank website.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone

from apps.disclosures.models import TenantDisclosureItem
from apps.disclosures.services import approve, attach_document, ensure_checklist, publish, submit, upsert_draft
from apps.documents.models import DocumentCategory, FileAsset
from apps.documents.services import build_storage_path
from apps.public_site.models import (
    ContactDirectoryEntry,
    ContentStatus as PublicContentStatus,
    GalleryAlbum,
    GalleryImage,
    Notice,
    NoticeCategory,
    PublicNavigationItem,
    PublicPage,
)
from apps.search.services import index_notice, index_public_document, index_public_page
from apps.tenants.models import Tenant, TenantSettings, TenantTheme

from .demo_blueprints import (
    DemoDisclosureExample,
    DemoNavigationItem,
    DemoWebsiteBlueprint,
    get_demo_blueprint,
    recommended_demo_blueprint_key,
    validate_demo_blueprint_catalog,
)
from .models import FooterColumn, FooterLink, HomepageSection, PublicLinkGroup, PublicQuickLink, WebsiteConfig
from .sample_guidance import SAMPLE_UNEDITED, sample_content_metadata_payload
from .services import apply_preset_to_tenant, ensure_page_type_catalog, ensure_system_presets, ensure_website_config


DISCLOSURE_CODE_MAP: dict[str, str] = {
    "INSTITUTION-PROFILE": "UGC-A-01",
    "PROGRAMMES-FEES": "UGC-D-01",
    "ANNUAL-REPORTS": "UGC-A-07",
    "CONTACT-RTI": "UGC-J-01",
    "ACADEMIC-CALENDAR": "UGC-C-02",
    "COMMITTEES-CELLS": "UGC-B-12",
    "APPROVALS-RECOGNITIONS": "UGC-A-06",
    "RESEARCH-PROFILE": "UGC-E-01",
}

HOMEPAGE_SECTION_TYPE_MAP: dict[str, str] = {
    "hero": HomepageSection.SectionType.HERO_SLIDER,
    "hero_slider": HomepageSection.SectionType.HERO_SLIDER,
    "notice_ticker": HomepageSection.SectionType.NOTICE_TICKER,
    "quick_links": HomepageSection.SectionType.QUICK_LINKS,
    "authority_message": HomepageSection.SectionType.VC_MESSAGE,
    "statistics": HomepageSection.SectionType.STATISTICS,
    "programs_grid": HomepageSection.SectionType.PROGRAMS_GRID,
    "document_list": HomepageSection.SectionType.DOCUMENT_LIST,
    "gallery_strip": HomepageSection.SectionType.GALLERY_STRIP,
    "accreditation_badges": HomepageSection.SectionType.ACCREDITATION_BADGES,
    "custom_html_limited": HomepageSection.SectionType.CUSTOM_HTML_LIMITED,
}

HOMEPAGE_SOURCE_TYPE_MAP: dict[str, str] = {
    "manual": HomepageSection.SourceType.MANUAL,
    "notices": HomepageSection.SourceType.NOTICES,
    "documents": HomepageSection.SourceType.DOCUMENTS,
    "gallery": HomepageSection.SourceType.GALLERY,
    "programs": HomepageSection.SourceType.PROGRAMS,
    "departments": HomepageSection.SourceType.DEPARTMENTS,
    "disclosures": HomepageSection.SourceType.DISCLOSURES,
    "external_link": HomepageSection.SourceType.EXTERNAL_LINK,
}

NOTICE_TYPE_MAP: dict[str, str] = {
    "announcement": Notice.NoticeType.ANNOUNCEMENT,
    "admission": Notice.NoticeType.ADMISSION,
    "notice": Notice.NoticeType.NOTICE,
    "circular": Notice.NoticeType.CIRCULAR,
    "job_opening": Notice.NoticeType.JOB_OPENING,
    "tender": Notice.NoticeType.TENDER,
    "exam": Notice.NoticeType.EXAM,
    "other": Notice.NoticeType.OTHER,
}

NOTICE_CATEGORY_BY_TYPE: dict[str, tuple[str, str, str]] = {
    Notice.NoticeType.ANNOUNCEMENT: ("announcements", "Announcements", NoticeCategory.Audience.PUBLIC),
    Notice.NoticeType.ADMISSION: ("admissions", "Admission Notices", NoticeCategory.Audience.APPLICANT),
    Notice.NoticeType.CIRCULAR: ("circulars", "Circulars", NoticeCategory.Audience.PUBLIC),
    Notice.NoticeType.NOTICE: ("notices", "Notices", NoticeCategory.Audience.PUBLIC),
    Notice.NoticeType.JOB_OPENING: ("recruitment", "Recruitment", NoticeCategory.Audience.PUBLIC),
    Notice.NoticeType.TENDER: ("tenders", "Tenders", NoticeCategory.Audience.PUBLIC),
    Notice.NoticeType.EXAM: ("examinations", "Examination Notices", NoticeCategory.Audience.PUBLIC),
    Notice.NoticeType.OTHER: ("general", "General", NoticeCategory.Audience.PUBLIC),
}


@dataclass
class DemoBlueprintApplyResult:
    blueprint_key: str
    tenant_slug: str
    dry_run: bool
    force_update_existing: bool = False
    use_tenant_identity: bool = True
    created: dict[str, int] = field(default_factory=dict)
    updated: dict[str, int] = field(default_factory=dict)
    skipped: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    public_preview_url: str = ""

    def _counts(self, key: str) -> tuple[int, int, int]:
        return self.created.get(key, 0), self.updated.get(key, 0), self.skipped.get(key, 0)

    def add_created(self, key: str, amount: int = 1) -> None:
        self.created[key] = self.created.get(key, 0) + amount

    def add_updated(self, key: str, amount: int = 1) -> None:
        self.updated[key] = self.updated.get(key, 0) + amount

    def add_skipped(self, key: str, amount: int = 1) -> None:
        self.skipped[key] = self.skipped.get(key, 0) + amount

    def as_dict(self) -> dict[str, Any]:
        return {
            "blueprint_key": self.blueprint_key,
            "tenant_slug": self.tenant_slug,
            "dry_run": self.dry_run,
            "force_update_existing": self.force_update_existing,
            "use_tenant_identity": self.use_tenant_identity,
            "created": dict(sorted(self.created.items())),
            "updated": dict(sorted(self.updated.items())),
            "skipped": dict(sorted(self.skipped.items())),
            "warnings": list(self.warnings),
            "public_preview_url": self.public_preview_url,
        }


def _empty_counts(result: DemoBlueprintApplyResult) -> None:
    for key in [
        "website_config",
        "tenant_settings",
        "tenant_theme",
        "homepage_sections",
        "navigation_items",
        "quick_link_groups",
        "quick_links",
        "footer_columns",
        "footer_links",
        "pages",
        "notice_categories",
        "notices",
        "document_categories",
        "documents",
        "gallery_albums",
        "gallery_images",
        "contact_entries",
        "disclosure_items",
        "search_entries",
    ]:
        result.created.setdefault(key, 0)
        result.updated.setdefault(key, 0)
        result.skipped.setdefault(key, 0)


def _planned_result(tenant: Tenant, blueprint: DemoWebsiteBlueprint, *, force_update_existing: bool, use_tenant_identity: bool) -> DemoBlueprintApplyResult:
    result = DemoBlueprintApplyResult(
        blueprint_key=blueprint.key,
        tenant_slug=tenant.slug,
        dry_run=True,
        force_update_existing=force_update_existing,
        use_tenant_identity=use_tenant_identity,
        public_preview_url=f"/{tenant.slug}",
    )
    _empty_counts(result)
    result.created.update(
        {
            "website_config": 1,
            "tenant_settings": 1,
            "tenant_theme": 1,
            "homepage_sections": len(blueprint.homepage_sections),
            "navigation_items": _navigation_count(blueprint.navigation),
            "quick_link_groups": len(blueprint.quick_link_groups),
            "quick_links": sum(len(group.links) for group in blueprint.quick_link_groups),
            "footer_columns": len(blueprint.footer_columns),
            "footer_links": sum(len(column.links) for column in blueprint.footer_columns),
            "pages": len(blueprint.pages),
            "notices": len(blueprint.notices),
            "document_categories": len({doc.category_key for doc in blueprint.documents}),
            "documents": len(blueprint.documents) + sum(len(album.images) for album in blueprint.gallery_albums),
            "gallery_albums": len(blueprint.gallery_albums),
            "gallery_images": sum(len(album.images) for album in blueprint.gallery_albums),
            "contact_entries": len(blueprint.contact_directory),
            "disclosure_items": len(blueprint.disclosures),
        }
    )
    return result


@transaction.atomic
def apply_demo_blueprint_to_tenant(
    tenant: Tenant,
    blueprint_key: str | None = None,
    *,
    actor=None,
    force_update_existing: bool = False,
    dry_run: bool = False,
    use_tenant_identity: bool = True,
) -> DemoBlueprintApplyResult:
    """Apply a complete sample public website blueprint to one tenant.

    The service is idempotent and must be called only from explicit write paths
    such as a management command or a future POST endpoint.  It creates normal
    editable website-builder records rather than special hidden demo records.
    """

    key = blueprint_key or recommended_demo_blueprint_key(tenant.institution_type)
    blueprint = get_demo_blueprint(key)
    catalog_problems = validate_demo_blueprint_catalog()
    if catalog_problems:
        raise ValueError("Demo blueprint catalog is invalid: " + "; ".join(catalog_problems[:5]))

    if dry_run:
        return _planned_result(
            tenant,
            blueprint,
            force_update_existing=force_update_existing,
            use_tenant_identity=use_tenant_identity,
        )

    result = DemoBlueprintApplyResult(
        blueprint_key=blueprint.key,
        tenant_slug=tenant.slug,
        dry_run=False,
        force_update_existing=force_update_existing,
        use_tenant_identity=use_tenant_identity,
        public_preview_url=f"/{tenant.slug}",
    )
    _empty_counts(result)

    ensure_system_presets()
    ensure_page_type_catalog()
    preset_key = blueprint.theme_hint if blueprint.theme_hint in {"university_classic", "hindi_state_university", "minimal_college"} else "university_classic"
    apply_preset_to_tenant(tenant, preset_key, force_update_existing=force_update_existing)

    identity = _identity_payload(tenant, blueprint, use_tenant_identity=use_tenant_identity)
    documents_by_key = _sync_documents(tenant, blueprint, result, force_update_existing=force_update_existing, identity=identity)
    _sync_website_identity(tenant, blueprint, result, force_update_existing=force_update_existing, identity=identity)
    _sync_pages(tenant, blueprint, result, force_update_existing=force_update_existing, identity=identity)
    _sync_homepage_sections(tenant, blueprint, result, force_update_existing=force_update_existing, identity=identity)
    _sync_navigation(tenant, blueprint, result, force_update_existing=force_update_existing)
    _sync_quick_links(tenant, blueprint, result, force_update_existing=force_update_existing)
    _sync_footer(tenant, blueprint, result, force_update_existing=force_update_existing)
    _sync_notices(tenant, blueprint, result, force_update_existing=force_update_existing, identity=identity, documents_by_key=documents_by_key)
    _sync_gallery(tenant, blueprint, result, force_update_existing=force_update_existing, identity=identity)
    _sync_contacts(tenant, blueprint, result, force_update_existing=force_update_existing, identity=identity)
    _sync_disclosures(
        tenant,
        blueprint,
        result,
        actor=actor,
        force_update_existing=force_update_existing,
        identity=identity,
        documents_by_key=documents_by_key,
    )
    return result


def _navigation_count(items: tuple[DemoNavigationItem, ...]) -> int:
    return sum(1 + _navigation_count(item.children) for item in items)


def _identity_payload(tenant: Tenant, blueprint: DemoWebsiteBlueprint, *, use_tenant_identity: bool) -> dict[str, str]:
    institution_name = tenant.name if use_tenant_identity else blueprint.sample_institution_name
    short_name = tenant.short_name or institution_name if use_tenant_identity else blueprint.sample_short_name
    city = tenant.city or blueprint.city
    state = tenant.state or blueprint.state
    return {
        "institution_name": institution_name,
        "sample_institution_name": blueprint.sample_institution_name,
        "short_name": short_name,
        "sample_short_name": blueprint.sample_short_name,
        "city": city,
        "state": state,
        "email": tenant.primary_email or f"contact@{tenant.slug}.local",
        "phone": tenant.primary_phone or "+91-0000000000",
        "address": tenant.address or f"{institution_name}, {city}, {state}",
        "tenant_slug": tenant.slug,
    }


def _render_text(value: Any, identity: dict[str, str]) -> Any:
    if isinstance(value, str):
        return (
            value.replace(identity["sample_institution_name"], identity["institution_name"])
            .replace(identity["sample_short_name"], identity["short_name"])
            .replace("{tenantSlug}", identity.get("tenant_slug", ""))
        )
    if isinstance(value, dict):
        return {key: _render_text(item, identity) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_render_text(item, identity) for item in value]
    return value


def _tenant_url(tenant: Tenant, url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return f"/{tenant.slug}"
    if raw.startswith(("http://", "https://", "mailto:", "tel:", "#")):
        return raw
    if raw == "/":
        return f"/{tenant.slug}"
    trimmed = raw.strip("/")
    if trimmed == tenant.slug or trimmed.startswith(f"{tenant.slug}/"):
        return f"/{trimmed}"
    return f"/{tenant.slug}/{trimmed}"


def _sync_website_identity(
    tenant: Tenant,
    blueprint: DemoWebsiteBlueprint,
    result: DemoBlueprintApplyResult,
    *,
    force_update_existing: bool,
    identity: dict[str, str],
) -> None:
    config = ensure_website_config(tenant)
    config_fields = []
    expected_counts = {
        "homepage_sections": len(blueprint.homepage_sections),
        "navigation_items": _navigation_count(blueprint.navigation),
        "quick_link_groups": len(blueprint.quick_link_groups),
        "quick_links": sum(len(group.links) for group in blueprint.quick_link_groups),
        "footer_columns": len(blueprint.footer_columns),
        "footer_links": sum(len(column.links) for column in blueprint.footer_columns),
        "pages": len(blueprint.pages),
        "notices": len(blueprint.notices),
        "documents": len(blueprint.documents),
        "gallery_albums": len(blueprint.gallery_albums),
        "gallery_images": sum(len(album.images) for album in blueprint.gallery_albums),
        "contact_entries": len(blueprint.contact_directory),
        "disclosure_examples": len(blueprint.disclosures),
    }
    updates = {
        "site_title": identity["institution_name"],
        "tagline": "Editable complete sample website — replace every sample item before launch.",
        "homepage_meta_title": identity["institution_name"],
        "homepage_meta_description": blueprint.summary,
        "enable_notice_ticker": True,
        "enable_search": True,
        "enable_accessibility_toolbar": True,
        "enable_breadcrumbs": True,
        "sample_content_metadata": sample_content_metadata_payload(
            blueprint_key=blueprint.key,
            editable_scope=blueprint.editable_scope,
            expected_counts=expected_counts,
        ),
    }
    for field_name, value in updates.items():
        current = getattr(config, field_name)
        if force_update_existing or current in ("", None) or current != value:
            setattr(config, field_name, value)
            config_fields.append(field_name)
    if config_fields:
        config_fields.append("updated_at")
        config.save(update_fields=config_fields)
        result.add_updated("website_config")
    else:
        result.add_skipped("website_config")

    settings, settings_created = TenantSettings.objects.get_or_create(tenant=tenant)
    if settings_created:
        result.add_created("tenant_settings")
    else:
        result.add_skipped("tenant_settings")

    theme, theme_created = TenantTheme.objects.get_or_create(tenant=tenant)
    if theme_created:
        result.add_created("tenant_theme")
    else:
        result.add_skipped("tenant_theme")


def _sync_pages(
    tenant: Tenant,
    blueprint: DemoWebsiteBlueprint,
    result: DemoBlueprintApplyResult,
    *,
    force_update_existing: bool,
    identity: dict[str, str],
) -> None:
    now = timezone.now()
    admissions_document_keys = set(blueprint.admissions.document_keys)
    for page in blueprint.pages:
        structured = _render_text(page.structured_content, identity)
        if page.slug == "admissions":
            structured = {
                **structured,
                "admissions_information": {
                    "title": _render_text(blueprint.admissions.title, identity),
                    "overview": _render_text(blueprint.admissions.overview, identity),
                    "admission_link": blueprint.admissions.admission_link,
                    "important_dates": list(blueprint.admissions.important_dates),
                    "notice_keys": list(blueprint.admissions.notice_keys),
                    "document_keys": sorted(admissions_document_keys),
                    "contact_email": blueprint.admissions.contact_email,
                    "contact_phone": blueprint.admissions.contact_phone,
                    "instructions": list(blueprint.admissions.instructions),
                },
                "scope": "informational_only",
            }
        structured = {
            **structured,
            "sample_blueprint_key": blueprint.key,
            "sample_content_status": SAMPLE_UNEDITED,
            "sample_edit_guidance": "Replace this sample page with institution-approved content, links and documents before launch.",
        }
        defaults = {
            "title": _render_text(page.title, identity),
            "summary": _render_text(page.summary, identity),
            "page_type_key": page.page_type_key,
            "content_body": _render_text(page.content_body, identity),
            "structured_content": structured,
            "status": PublicContentStatus.PUBLISHED,
            "seo_title": _render_text(page.seo_title, identity),
            "seo_description": _render_text(page.seo_description, identity),
            "published_at": now,
        }
        obj = PublicPage.objects.filter(tenant=tenant, slug=page.slug).first()
        if obj is None:
            obj = PublicPage.objects.create(tenant=tenant, slug=page.slug, created_by=None, updated_by=None, **defaults)
            result.add_created("pages")
        elif force_update_existing:
            for field_name, value in defaults.items():
                setattr(obj, field_name, value)
            obj.save(update_fields=[*defaults.keys(), "updated_at"])
            result.add_updated("pages")
        else:
            result.add_skipped("pages")
        index_public_page(obj)
        result.add_updated("search_entries")


def _sync_homepage_sections(
    tenant: Tenant,
    blueprint: DemoWebsiteBlueprint,
    result: DemoBlueprintApplyResult,
    *,
    force_update_existing: bool,
    identity: dict[str, str],
) -> None:
    for section in blueprint.homepage_sections:
        section_type = HOMEPAGE_SECTION_TYPE_MAP.get(section.section_type, HomepageSection.SectionType.CUSTOM_HTML_LIMITED)
        source_type = HOMEPAGE_SOURCE_TYPE_MAP.get(section.source_type, HomepageSection.SourceType.MANUAL)
        content = _render_text(section.content, identity)
        content["sample_summary"] = _render_text(section.summary, identity)
        content["sample_blueprint_key"] = blueprint.key
        content["sample_content_status"] = SAMPLE_UNEDITED
        content["sample_edit_guidance"] = "Review this homepage section and replace sample text, counters, links or images before launch."
        defaults = {
            "title": _render_text(section.title, identity),
            "subtitle": _render_text(section.summary, identity),
            "section_type": section_type,
            "source_type": source_type,
            "content": _normalize_urls_for_tenant(tenant, content),
            "layout": {"sample_blueprint_key": blueprint.key},
            "style": {},
            "sequence": section.sequence,
            "is_active": True,
        }
        obj = HomepageSection.objects.filter(tenant=tenant, section_key=section.key).first()
        if obj is None:
            HomepageSection.objects.create(tenant=tenant, section_key=section.key, **defaults)
            result.add_created("homepage_sections")
        elif force_update_existing:
            for field_name, value in defaults.items():
                setattr(obj, field_name, value)
            obj.save(update_fields=[*defaults.keys(), "updated_at"])
            result.add_updated("homepage_sections")
        else:
            result.add_skipped("homepage_sections")


def _sync_navigation(
    tenant: Tenant,
    blueprint: DemoWebsiteBlueprint,
    result: DemoBlueprintApplyResult,
    *,
    force_update_existing: bool,
) -> None:
    for item in blueprint.navigation:
        _sync_navigation_item(tenant, item, result, parent=None, force_update_existing=force_update_existing)


def _sync_navigation_item(
    tenant: Tenant,
    item: DemoNavigationItem,
    result: DemoBlueprintApplyResult,
    *,
    parent: PublicNavigationItem | None,
    force_update_existing: bool,
) -> PublicNavigationItem:
    url = _tenant_url(tenant, item.url)
    defaults = {
        "parent": parent,
        "menu_area": item.menu_area,
        "link_type": item.link_type,
        "sequence": item.sequence,
        "is_active": True,
        "opens_new_tab": False,
        "permission_visibility": f"sample:{result.blueprint_key}",
    }
    obj = PublicNavigationItem.objects.filter(tenant=tenant, parent=parent, label=item.label, url=url).first()
    if obj is None:
        obj = PublicNavigationItem.objects.create(tenant=tenant, label=item.label, url=url, **defaults)
        result.add_created("navigation_items")
    elif force_update_existing:
        for field_name, value in defaults.items():
            setattr(obj, field_name, value)
        obj.save(update_fields=[*defaults.keys(), "updated_at"])
        result.add_updated("navigation_items")
    else:
        result.add_skipped("navigation_items")
    for child in item.children:
        _sync_navigation_item(tenant, child, result, parent=obj, force_update_existing=force_update_existing)
    return obj


def _sync_quick_links(
    tenant: Tenant,
    blueprint: DemoWebsiteBlueprint,
    result: DemoBlueprintApplyResult,
    *,
    force_update_existing: bool,
) -> None:
    for group in blueprint.quick_link_groups:
        defaults = {"audience": PublicLinkGroup.Audience.PUBLIC, "sequence": group.sequence, "is_active": True}
        obj = PublicLinkGroup.objects.filter(tenant=tenant, area=group.area, name=group.name).first()
        if obj is None:
            obj = PublicLinkGroup.objects.create(tenant=tenant, area=group.area, name=group.name, **defaults)
            result.add_created("quick_link_groups")
        elif force_update_existing:
            for field_name, value in defaults.items():
                setattr(obj, field_name, value)
            obj.save(update_fields=[*defaults.keys(), "updated_at"])
            result.add_updated("quick_link_groups")
        else:
            result.add_skipped("quick_link_groups")
        for link in group.links:
            url = _tenant_url(tenant, link.url)
            link_defaults = {"icon_key": link.icon_key, "sequence": link.sequence, "is_active": True}
            quick_link = PublicQuickLink.objects.filter(tenant=tenant, group=obj, label=link.label, url=url).first()
            if quick_link is None:
                PublicQuickLink.objects.create(tenant=tenant, group=obj, label=link.label, url=url, **link_defaults)
                result.add_created("quick_links")
            elif force_update_existing:
                for field_name, value in link_defaults.items():
                    setattr(quick_link, field_name, value)
                quick_link.save(update_fields=[*link_defaults.keys(), "updated_at"])
                result.add_updated("quick_links")
            else:
                result.add_skipped("quick_links")


def _sync_footer(
    tenant: Tenant,
    blueprint: DemoWebsiteBlueprint,
    result: DemoBlueprintApplyResult,
    *,
    force_update_existing: bool,
) -> None:
    for column in blueprint.footer_columns:
        defaults = {"sequence": column.sequence, "is_active": True}
        obj = FooterColumn.objects.filter(tenant=tenant, title=column.title).first()
        if obj is None:
            obj = FooterColumn.objects.create(tenant=tenant, title=column.title, **defaults)
            result.add_created("footer_columns")
        elif force_update_existing:
            for field_name, value in defaults.items():
                setattr(obj, field_name, value)
            obj.save(update_fields=[*defaults.keys(), "updated_at"])
            result.add_updated("footer_columns")
        else:
            result.add_skipped("footer_columns")
        for link in column.links:
            url = _tenant_url(tenant, link.url)
            link_defaults = {"link_type": FooterLink.LinkType.INTERNAL_PAGE, "sequence": link.sequence, "is_active": True}
            footer_link = FooterLink.objects.filter(tenant=tenant, column=obj, label=link.label, url=url).first()
            if footer_link is None:
                FooterLink.objects.create(tenant=tenant, column=obj, label=link.label, url=url, **link_defaults)
                result.add_created("footer_links")
            elif force_update_existing:
                for field_name, value in link_defaults.items():
                    setattr(footer_link, field_name, value)
                footer_link.save(update_fields=[*link_defaults.keys(), "updated_at"])
                result.add_updated("footer_links")
            else:
                result.add_skipped("footer_links")


def _sync_documents(
    tenant: Tenant,
    blueprint: DemoWebsiteBlueprint,
    result: DemoBlueprintApplyResult,
    *,
    force_update_existing: bool,
    identity: dict[str, str],
) -> dict[str, FileAsset]:
    documents_by_key: dict[str, FileAsset] = {}
    for sequence, doc in enumerate(blueprint.documents, start=1):
        category = _sync_document_category(tenant, result, doc.category_key, doc.category_name, sequence)
        metadata = {
            "title": _render_text(doc.title, identity),
            "description": _render_text(doc.description, identity),
            "sample_document_key": doc.key,
            "sample_blueprint_key": blueprint.key,
            "sample_content_status": SAMPLE_UNEDITED,
            "sample_edit_guidance": "Replace this generated placeholder with the approved public document before launch.",
            "public_label": _render_text(doc.title, identity),
        }
        asset = FileAsset.objects.filter(tenant=tenant, metadata__sample_document_key=doc.key).first()
        defaults = {
            "category": category,
            "mime_type": doc.mime_type,
            "visibility": FileAsset.Visibility.PUBLIC,
            "metadata": metadata,
        }
        if asset is None:
            asset = FileAsset.objects.create(tenant=tenant, original_filename=doc.original_filename, size_bytes=0, **defaults)
            result.add_created("documents")
            _write_document_placeholder(asset, doc.title, identity)
        elif force_update_existing:
            for field_name, value in defaults.items():
                setattr(asset, field_name, value)
            if asset.original_filename != doc.original_filename:
                asset.original_filename = doc.original_filename
            asset.save(update_fields=["category", "mime_type", "visibility", "metadata", "original_filename", "updated_at"])
            _write_document_placeholder(asset, doc.title, identity, force=True)
            result.add_updated("documents")
        else:
            result.add_skipped("documents")
        index_public_document(asset)
        result.add_updated("search_entries")
        documents_by_key[doc.key] = asset
    return documents_by_key


def _sync_document_category(tenant: Tenant, result: DemoBlueprintApplyResult, key: str, name: str, sequence: int) -> DocumentCategory:
    obj = DocumentCategory.objects.filter(tenant=tenant, key=key).first()
    defaults = {
        "name": name,
        "description": f"Sample {name.lower()} documents for the editable public website.",
        "audience": DocumentCategory.Audience.PUBLIC,
        "public_by_default": True,
        "sequence": sequence,
        "is_active": True,
    }
    if obj is None:
        obj = DocumentCategory.objects.create(tenant=tenant, key=key, **defaults)
        result.add_created("document_categories")
    else:
        result.add_skipped("document_categories")
    return obj


def _write_document_placeholder(asset: FileAsset, title: str, identity: dict[str, str], *, force: bool = False) -> None:
    desired_path = build_storage_path(asset, FileAsset.Visibility.PUBLIC)
    if asset.storage_path and default_storage.exists(asset.storage_path) and not force:
        return
    pdf = _minimal_pdf_bytes(_render_text(title, identity), identity["institution_name"])
    if default_storage.exists(desired_path) and force:
        default_storage.delete(desired_path)
    saved_path = default_storage.save(desired_path, ContentFile(pdf))
    asset.storage_path = saved_path
    asset.size_bytes = len(pdf)
    asset.save(update_fields=["storage_path", "size_bytes", "updated_at"])


def _minimal_pdf_bytes(title: str, institution_name: str) -> bytes:
    text = f"{title} - sample document for {institution_name}. Replace this file before launch."
    safe_text = text.replace("(", "[").replace(")", "]")[:180]
    stream = f"BT /F1 12 Tf 72 720 Td ({safe_text}) Tj ET"
    return (
        "%PDF-1.4\n"
        "1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        "2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
        "3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n"
        "4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n"
        f"5 0 obj << /Length {len(stream)} >> stream\n{stream}\nendstream endobj\n"
        "trailer << /Root 1 0 R >>\n%%EOF\n"
    ).encode("latin-1", errors="replace")


def _sync_notices(
    tenant: Tenant,
    blueprint: DemoWebsiteBlueprint,
    result: DemoBlueprintApplyResult,
    *,
    force_update_existing: bool,
    identity: dict[str, str],
    documents_by_key: dict[str, FileAsset],
) -> None:
    now = timezone.now()
    for notice in blueprint.notices:
        notice_type = NOTICE_TYPE_MAP.get(notice.notice_type, Notice.NoticeType.NOTICE)
        category_key, category_name, audience = NOTICE_CATEGORY_BY_TYPE[notice_type]
        category = _sync_notice_category(tenant, result, category_key, category_name, audience)
        file_asset = None
        if notice.key == "admission-info":
            file_asset = documents_by_key.get("prospectus")
        defaults = {
            "category": category,
            "body": _render_text(notice.body, identity),
            "notice_type": notice_type,
            "status": PublicContentStatus.PUBLISHED,
            "published_at": now,
            "expires_at": None,
            "is_urgent": notice.is_urgent,
            "show_in_ticker": notice.show_in_ticker,
            "file_asset": file_asset,
        }
        obj = Notice.objects.filter(tenant=tenant, title=_render_text(notice.title, identity)).first()
        if obj is None:
            obj = Notice.objects.create(tenant=tenant, title=_render_text(notice.title, identity), **defaults)
            result.add_created("notices")
        elif force_update_existing:
            for field_name, value in defaults.items():
                setattr(obj, field_name, value)
            obj.save(update_fields=[*defaults.keys(), "updated_at"])
            result.add_updated("notices")
        else:
            result.add_skipped("notices")
        index_notice(obj)
        result.add_updated("search_entries")


def _sync_notice_category(tenant: Tenant, result: DemoBlueprintApplyResult, key: str, name: str, audience: str) -> NoticeCategory:
    obj = NoticeCategory.objects.filter(tenant=tenant, key=key).first()
    defaults = {
        "name": name,
        "description": f"Sample {name.lower()} category for public notices.",
        "audience": audience,
        "show_in_public_filters": True,
        "sequence": len(key),
        "is_active": True,
    }
    if obj is None:
        obj = NoticeCategory.objects.create(tenant=tenant, key=key, **defaults)
        result.add_created("notice_categories")
    else:
        result.add_skipped("notice_categories")
    return obj


def _sync_gallery(
    tenant: Tenant,
    blueprint: DemoWebsiteBlueprint,
    result: DemoBlueprintApplyResult,
    *,
    force_update_existing: bool,
    identity: dict[str, str],
) -> None:
    gallery_category = _sync_document_category(tenant, result, "gallery", "Gallery", 99)
    for album in blueprint.gallery_albums:
        album_defaults = {
            "title": _render_text(album.title, identity),
            "description": _render_text(album.description, identity),
            "status": PublicContentStatus.PUBLISHED,
        }
        album_obj = GalleryAlbum.objects.filter(tenant=tenant, slug=album.slug).first()
        if album_obj is None:
            album_obj = GalleryAlbum.objects.create(tenant=tenant, slug=album.slug, **album_defaults)
            result.add_created("gallery_albums")
        elif force_update_existing:
            for field_name, value in album_defaults.items():
                setattr(album_obj, field_name, value)
            album_obj.save(update_fields=[*album_defaults.keys(), "updated_at"])
            result.add_updated("gallery_albums")
        else:
            result.add_skipped("gallery_albums")
        for image in album.images:
            filename = image.original_filename.rsplit(".", 1)[0] + ".svg"
            asset = FileAsset.objects.filter(tenant=tenant, metadata__sample_gallery_image_key=image.key).first()
            asset_defaults = {
                "category": gallery_category,
                "mime_type": "image/svg+xml",
                "visibility": FileAsset.Visibility.PUBLIC,
                "metadata": {
                    "title": _render_text(image.caption, identity),
                    "alt_text": _render_text(image.alt_text, identity),
                    "sample_gallery_image_key": image.key,
                    "sample_blueprint_key": blueprint.key,
                    "sample_content_status": SAMPLE_UNEDITED,
                    "sample_edit_guidance": "Replace this generated SVG placeholder with a real public image and verified alt text before launch.",
                },
            }
            if asset is None:
                asset = FileAsset.objects.create(tenant=tenant, original_filename=filename, size_bytes=0, **asset_defaults)
                _write_gallery_svg(asset, image.caption, identity)
                result.add_created("documents")
            elif force_update_existing:
                for field_name, value in asset_defaults.items():
                    setattr(asset, field_name, value)
                asset.original_filename = filename
                asset.save(update_fields=["category", "mime_type", "visibility", "metadata", "original_filename", "updated_at"])
                _write_gallery_svg(asset, image.caption, identity, force=True)
                result.add_updated("documents")
            else:
                result.add_skipped("documents")
            gallery_image = GalleryImage.objects.filter(tenant=tenant, album=album_obj, file_asset=asset).first()
            image_defaults = {"caption": _render_text(image.caption, identity), "sequence": _image_sequence(image.key)}
            if gallery_image is None:
                GalleryImage.objects.create(tenant=tenant, album=album_obj, file_asset=asset, **image_defaults)
                result.add_created("gallery_images")
            elif force_update_existing:
                for field_name, value in image_defaults.items():
                    setattr(gallery_image, field_name, value)
                gallery_image.save(update_fields=[*image_defaults.keys(), "updated_at"])
                result.add_updated("gallery_images")
            else:
                result.add_skipped("gallery_images")


def _write_gallery_svg(asset: FileAsset, caption: str, identity: dict[str, str], *, force: bool = False) -> None:
    desired_path = build_storage_path(asset, FileAsset.Visibility.PUBLIC)
    if asset.storage_path and default_storage.exists(asset.storage_path) and not force:
        return
    title = _render_text(caption, identity)
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675">'
        '<rect width="1200" height="675" fill="#e0f2fe"/>'
        '<rect x="100" y="150" width="1000" height="360" rx="28" fill="#1e3a8a"/>'
        '<rect x="170" y="230" width="160" height="120" fill="#bfdbfe"/>'
        '<rect x="380" y="230" width="160" height="120" fill="#bfdbfe"/>'
        '<rect x="590" y="230" width="160" height="120" fill="#bfdbfe"/>'
        '<rect x="800" y="230" width="160" height="120" fill="#bfdbfe"/>'
        f'<text x="600" y="90" text-anchor="middle" font-family="Arial" font-size="44" font-weight="700" fill="#0f172a">{_xml_escape(identity["institution_name"])}</text>'
        f'<text x="600" y="590" text-anchor="middle" font-family="Arial" font-size="36" fill="#334155">{_xml_escape(title)}</text>'
        '</svg>'
    ).encode("utf-8")
    if default_storage.exists(desired_path) and force:
        default_storage.delete(desired_path)
    saved_path = default_storage.save(desired_path, ContentFile(svg))
    asset.storage_path = saved_path
    asset.size_bytes = len(svg)
    asset.save(update_fields=["storage_path", "size_bytes", "updated_at"])


def _image_sequence(key: str) -> int:
    tail = str(key).rsplit("-", 1)[-1]
    return int(tail) if tail.isdigit() else 0


def _sync_contacts(
    tenant: Tenant,
    blueprint: DemoWebsiteBlueprint,
    result: DemoBlueprintApplyResult,
    *,
    force_update_existing: bool,
    identity: dict[str, str],
) -> None:
    for entry in blueprint.contact_directory:
        email = entry.email.replace(blueprint.sample_short_name.lower().replace(" ", ""), tenant.slug)
        defaults = {
            "name": _render_text(entry.name, identity),
            "designation": _render_text(entry.designation, identity),
            "department_name": _render_text(entry.department_name, identity),
            "phone": entry.phone,
            "email": email,
            "sequence": entry.sequence,
        }
        obj = ContactDirectoryEntry.objects.filter(tenant=tenant, email=email).first()
        if obj is None:
            ContactDirectoryEntry.objects.create(tenant=tenant, **defaults)
            result.add_created("contact_entries")
        elif force_update_existing:
            for field_name, value in defaults.items():
                setattr(obj, field_name, value)
            obj.save(update_fields=[*defaults.keys(), "updated_at"])
            result.add_updated("contact_entries")
        else:
            result.add_skipped("contact_entries")


def _sync_disclosures(
    tenant: Tenant,
    blueprint: DemoWebsiteBlueprint,
    result: DemoBlueprintApplyResult,
    *,
    actor,
    force_update_existing: bool,
    identity: dict[str, str],
    documents_by_key: dict[str, FileAsset],
) -> None:
    ensure_checklist(tenant)
    for disclosure in blueprint.disclosures:
        item_code = DISCLOSURE_CODE_MAP.get(disclosure.code)
        if not item_code:
            result.warnings.append(f"Skipped disclosure {disclosure.code}: no UGC mapping available.")
            result.add_skipped("disclosure_items")
            continue
        item = TenantDisclosureItem.objects.filter(tenant=tenant, definition__code=item_code).select_related("definition").first()
        if item is None:
            result.warnings.append(f"Skipped disclosure {disclosure.code}: checklist item {item_code} is missing.")
            result.add_skipped("disclosure_items")
            continue
        if item.status == TenantDisclosureItem.Status.PUBLISHED and item.current_version_id and not force_update_existing:
            result.add_skipped("disclosure_items")
            continue
        try:
            _publish_disclosure_example(item, disclosure, actor=actor, identity=identity, documents_by_key=documents_by_key)
        except Exception as exc:  # keep sample generation resilient for optional compliance rows
            result.warnings.append(f"Skipped disclosure {disclosure.code}: {exc}")
            result.add_skipped("disclosure_items")
        else:
            if item.current_version_id:
                result.add_updated("disclosure_items")
            else:
                result.add_created("disclosure_items")


def _publish_disclosure_example(
    item: TenantDisclosureItem,
    disclosure: DemoDisclosureExample,
    *,
    actor,
    identity: dict[str, str],
    documents_by_key: dict[str, FileAsset],
) -> None:
    version = upsert_draft(
        item,
        actor,
        {
            "title": _render_text(disclosure.title, identity),
            "content_body": _render_text(disclosure.sample_summary, identity),
            "structured_data": {
                "sample_section": disclosure.section,
                "sample_content_type": disclosure.content_type,
                "source": "L6 demo blueprint",
            },
            "external_links": list(disclosure.external_links),
        },
    )
    document = documents_by_key.get(disclosure.document_key or "")
    if document and not version.documents.filter(file_asset=document).exists():
        attach_document(item, actor, document.id, label=_render_text(disclosure.title, identity), is_primary=True)
    submit(item, actor)
    approve(item, actor)
    publish(item, actor)


def _normalize_urls_for_tenant(tenant: Tenant, value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _normalize_urls_for_tenant(tenant, item) for key, item in value.items()}
    if isinstance(value, list):
        return [_normalize_urls_for_tenant(tenant, item) for item in value]
    if isinstance(value, str) and value.startswith("/"):
        return _tenant_url(tenant, value)
    return value


def _xml_escape(value: str) -> str:
    return (
        str(value or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


__all__ = [
    "DemoBlueprintApplyResult",
    "apply_demo_blueprint_to_tenant",
]
