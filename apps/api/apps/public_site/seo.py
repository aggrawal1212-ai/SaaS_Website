from __future__ import annotations

from dataclasses import dataclass
from html import escape
from urllib.parse import quote

from django.conf import settings
from django.http import Http404
from django.utils import timezone
from rest_framework.exceptions import NotFound

from apps.disclosures.models import TenantDisclosureItem
from apps.documents.models import FileAsset
from apps.public_site.models import ContentStatus, GalleryAlbum, Notice, PublicPage
from apps.public_site.public_access import PublicSiteMaintenance, tenant_settings_or_defaults
from apps.tenants.models import Tenant
from apps.website_config.models import WebsiteConfig
from apps.website_config.services import website_config_or_defaults
from .public_urls import public_url_payload, tenant_public_url, tenant_public_url_context


@dataclass(frozen=True)
class PublicSeoEntry:
    path: str
    changefreq: str = "weekly"
    priority: str = "0.7"
    lastmod: object | None = None


def public_frontend_base_url(request=None) -> str:
    configured = getattr(settings, "FRONTEND_BASE_URL", "") or "http://localhost:3000"
    return configured.rstrip("/")


def public_tenant_base_url(tenant: Tenant, request=None) -> str:
    return tenant_public_url_context(tenant, request=request).base_url


def _tenant_for_public_seo(tenant_slug: str, *, allow_maintenance: bool = False) -> tuple[Tenant, WebsiteConfig, bool]:
    tenant = Tenant.objects.filter(slug=tenant_slug, status=Tenant.Status.ACTIVE).first()
    if tenant is None:
        raise Http404("This institution website is not publicly available.")

    tenant_settings = tenant_settings_or_defaults(tenant)
    if not tenant_settings.public_site_enabled:
        raise Http404("This institution website is not publicly available.")

    config = website_config_or_defaults(tenant)
    if config.maintenance_mode and not allow_maintenance:
        detail = config.maintenance_message.strip() or PublicSiteMaintenance.default_detail
        raise PublicSiteMaintenance(detail=detail)
    return tenant, config, bool(config.maintenance_mode)


def robots_directives(config: WebsiteConfig, *, under_maintenance: bool = False) -> dict[str, object]:
    if under_maintenance:
        return {
            "policy": "maintenance_disallow",
            "x_robots_tag": "noindex, nofollow",
            "lines": ["User-agent: *", "Disallow: /"],
        }

    if config.robots_policy == WebsiteConfig.RobotsPolicy.NOINDEX_NOFOLLOW:
        return {
            "policy": config.robots_policy,
            "x_robots_tag": "noindex, nofollow",
            "lines": ["User-agent: *", "Disallow: /"],
        }
    if config.robots_policy == WebsiteConfig.RobotsPolicy.NOINDEX_FOLLOW:
        return {
            "policy": config.robots_policy,
            "x_robots_tag": "noindex, follow",
            "lines": ["User-agent: *", "Allow: /"],
        }
    return {
        "policy": config.robots_policy,
        "x_robots_tag": "index, follow",
        "lines": ["User-agent: *", "Allow: /"],
    }


def public_robots_txt(tenant_slug: str, request=None) -> tuple[str, str]:
    tenant, config, under_maintenance = _tenant_for_public_seo(tenant_slug, allow_maintenance=True)
    directives = robots_directives(config, under_maintenance=under_maintenance)
    sitemap_url = tenant_public_url(tenant, "sitemap.xml", request=request)
    lines = [*directives["lines"], "", f"Sitemap: {sitemap_url}"]
    return "\n".join(lines).strip() + "\n", str(directives["x_robots_tag"])


def public_sitemap_entries(tenant_slug: str, request=None) -> tuple[Tenant, list[PublicSeoEntry]]:
    tenant, config, _ = _tenant_for_public_seo(tenant_slug, allow_maintenance=False)
    now = timezone.now()
    entries: list[PublicSeoEntry] = [PublicSeoEntry(path="", changefreq="daily", priority="1.0", lastmod=tenant.updated_at)]

    for page in PublicPage.objects.for_tenant(tenant).filter(status=ContentStatus.PUBLISHED).order_by("slug"):
        entries.append(
            PublicSeoEntry(
                path=f"pages/{quote(page.slug)}",
                changefreq="weekly",
                priority="0.8",
                lastmod=page.updated_at or page.published_at,
            )
        )

    notices = Notice.objects.for_tenant(tenant).filter(status=ContentStatus.PUBLISHED).exclude(expires_at__lt=now)
    entries.append(
        PublicSeoEntry(
            path="notices",
            changefreq="daily",
            priority="0.7",
            lastmod=notices.order_by("-updated_at").values_list("updated_at", flat=True).first(),
        )
    )

    documents = FileAsset.objects.filter(tenant=tenant, visibility=FileAsset.Visibility.PUBLIC)
    entries.append(
        PublicSeoEntry(
            path="documents",
            changefreq="weekly",
            priority="0.7",
            lastmod=documents.order_by("-updated_at").values_list("updated_at", flat=True).first(),
        )
    )

    disclosures = TenantDisclosureItem.objects.for_tenant(tenant).filter(
        status__in=[TenantDisclosureItem.Status.PUBLISHED, TenantDisclosureItem.Status.NOT_APPLICABLE]
    )
    entries.append(
        PublicSeoEntry(
            path="disclosures",
            changefreq="weekly",
            priority="0.9",
            lastmod=disclosures.order_by("-updated_at").values_list("updated_at", flat=True).first(),
        )
    )

    gallery = GalleryAlbum.objects.for_tenant(tenant).filter(status=ContentStatus.PUBLISHED)
    entries.append(
        PublicSeoEntry(
            path="gallery",
            changefreq="weekly",
            priority="0.6",
            lastmod=gallery.order_by("-updated_at").values_list("updated_at", flat=True).first(),
        )
    )

    entries.append(PublicSeoEntry(path="contact", changefreq="monthly", priority="0.6", lastmod=tenant.updated_at))

    if PublicPage.objects.for_tenant(tenant).filter(status=ContentStatus.PUBLISHED, slug="admissions").exists():
        entries.append(PublicSeoEntry(path="admissions", changefreq="weekly", priority="0.7", lastmod=tenant.updated_at))

    if config.enable_search:
        entries.append(PublicSeoEntry(path="search", changefreq="monthly", priority="0.4", lastmod=tenant.updated_at))
    return tenant, entries


def _xml_datetime(value) -> str:
    if not value:
        value = timezone.now()
    if timezone.is_naive(value):
        value = timezone.make_aware(value, timezone.get_current_timezone())
    return value.isoformat(timespec="seconds")


def public_sitemap_xml(tenant_slug: str, request=None) -> str:
    tenant, entries = public_sitemap_entries(tenant_slug, request=request)
    base_url = public_tenant_base_url(tenant, request)
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for entry in entries:
        loc = base_url if not entry.path else f"{base_url}/{entry.path.strip('/')}"
        lines.extend(
            [
                "  <url>",
                f"    <loc>{escape(loc)}</loc>",
                f"    <lastmod>{_xml_datetime(entry.lastmod)}</lastmod>",
                f"    <changefreq>{escape(entry.changefreq)}</changefreq>",
                f"    <priority>{escape(entry.priority)}</priority>",
                "  </url>",
            ]
        )
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def public_seo_status(tenant: Tenant) -> dict[str, object]:
    settings_obj = tenant_settings_or_defaults(tenant)
    config = website_config_or_defaults(tenant)
    public_enabled = tenant.status == Tenant.Status.ACTIVE and bool(settings_obj.public_site_enabled)
    routes = [
        tenant_public_url(tenant, ""),
        tenant_public_url(tenant, "pages"),
        tenant_public_url(tenant, "pages/[slug]"),
        tenant_public_url(tenant, "admissions"),
        tenant_public_url(tenant, "notices"),
        tenant_public_url(tenant, "documents"),
        tenant_public_url(tenant, "disclosures"),
        tenant_public_url(tenant, "gallery"),
        tenant_public_url(tenant, "contact"),
        tenant_public_url(tenant, "search"),
        tenant_public_url(tenant, "robots.txt"),
        tenant_public_url(tenant, "sitemap.xml"),
    ]
    homepage_metadata_configured = bool(config.homepage_meta_title.strip() and config.homepage_meta_description.strip())
    sitemap_available = public_enabled and not config.maintenance_mode
    robots_available = public_enabled
    return {
        "homepage_metadata_configured": homepage_metadata_configured,
        "robots_policy": config.robots_policy,
        "robots_available": robots_available,
        "sitemap_available": sitemap_available,
        "seo_files": {
            "robots_txt": tenant_public_url(tenant, "robots.txt") if robots_available else "",
            "sitemap_xml": tenant_public_url(tenant, "sitemap.xml") if sitemap_available else "",
        },
        "public_urls": public_url_payload(tenant),
        "discoverable_routes": routes,
        "discoverable_route_count": len(routes),
    }
