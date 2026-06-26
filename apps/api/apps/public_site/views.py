from django.conf import settings
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .cache import LONG_PUBLIC_CACHE_MAX_AGE, public_cache_response
from .seo import public_robots_txt, public_sitemap_xml
from .public_urls import public_url_payload, resolve_public_host

from apps.core.views import TenantDetailView, TenantListCreateView
from apps.documents.models import FileAsset
from apps.documents.services import change_asset_visibility
from apps.search.services import index_notice, index_public_page
from apps.tenants.middleware import get_current_tenant
from apps.observability.models import PublicAnalyticsEvent
from apps.observability.services import record_public_analytics_event
from apps.public_site.public_access import get_public_tenant_or_raise, tenant_settings_or_defaults, tenant_theme_or_defaults
from apps.website_config.sample_guidance import mark_file_asset_sample_reviewed, mark_public_page_sample_reviewed
from apps.accounts.subadmin_access import (
    filter_gallery_albums_for_subadmin,
    filter_gallery_images_for_subadmin,
    filter_notices_for_subadmin,
    filter_pages_for_subadmin,
)

from .models import (
    ContactDirectoryEntry,
    ContentStatus,
    GalleryAlbum,
    GalleryImage,
    Notice,
    NoticeCategory,
    PublicNavigationItem,
    PublicPage,
)
from .serializers import (
    ContactDirectoryEntrySerializer,
    GalleryAlbumSerializer,
    GalleryImageSerializer,
    NoticeCategorySerializer,
    NoticeSerializer,
    PublicNavigationItemSerializer,
    PublicPageSerializer,
)


class PublicPageListCreateView(TenantListCreateView):
    model = PublicPage
    serializer_class = PublicPageSerializer
    required_permission = {"POST": "public_pages.create"}
    publish_permission = "public_pages.publish"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return filter_pages_for_subadmin(self.request.user, tenant, PublicPage.objects.for_tenant(tenant)).order_by("title", "slug")

    def perform_create(self, serializer):
        self._check_publish(serializer)
        extra = {"tenant": get_current_tenant(self.request), "created_by": self.request.user}
        if serializer.validated_data.get("status") == ContentStatus.PUBLISHED:
            extra["published_at"] = timezone.now()
        page = serializer.save(**extra)
        index_public_page(page)


class PublicPageDetailView(TenantDetailView):
    model = PublicPage
    serializer_class = PublicPageSerializer
    required_permission = {"PATCH": "public_pages.edit", "PUT": "public_pages.edit", "DELETE": "public_pages.edit"}
    publish_permission = "public_pages.publish"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return filter_pages_for_subadmin(self.request.user, tenant, PublicPage.objects.for_tenant(tenant)).order_by("title", "slug")

    def perform_update(self, serializer):
        self._check_publish(serializer)
        extra = {"updated_by": self.request.user}
        if serializer.validated_data.get("status") == ContentStatus.PUBLISHED:
            extra["published_at"] = timezone.now()
        page = serializer.save(**extra)
        mark_public_page_sample_reviewed(page, self.request.user, reason="Sample page edited in public content editor.")
        index_public_page(page)

    def perform_destroy(self, instance):
        from apps.search.models import SearchIndexEntry
        from apps.search.services import PUBLIC_PAGE_SOURCE

        SearchIndexEntry.objects.filter(
            tenant=instance.tenant, source_type=PUBLIC_PAGE_SOURCE, source_id=instance.id
        ).delete()
        instance.delete()


class NoticeCategoryListCreateView(TenantListCreateView):
    model = NoticeCategory
    serializer_class = NoticeCategorySerializer
    required_permission = {"GET": "notices.create", "POST": "notices.create"}
    ordering = "sequence"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = NoticeCategory.objects.for_tenant(tenant).annotate(notice_count=Count("notices")).order_by("sequence", "name")
        is_active = self.request.query_params.get("is_active")
        if is_active in {"0", "false", "False"}:
            queryset = queryset.filter(is_active=False)
        elif is_active in {"1", "true", "True"}:
            queryset = queryset.filter(is_active=True)
        return queryset


class NoticeCategoryDetailView(TenantDetailView):
    model = NoticeCategory
    serializer_class = NoticeCategorySerializer
    required_permission = {
        "GET": "notices.create",
        "PATCH": "notices.create",
        "PUT": "notices.create",
        "DELETE": "notices.publish",
    }

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return NoticeCategory.objects.for_tenant(tenant).annotate(notice_count=Count("notices")).order_by("sequence", "name")


class NoticeListCreateView(TenantListCreateView):
    model = Notice
    serializer_class = NoticeSerializer
    required_permission = {"GET": "notices.create", "POST": "notices.create"}
    publish_permission = "notices.publish"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = Notice.objects.for_tenant(tenant).select_related("category", "file_asset").order_by("-published_at", "-created_at")
        category = (self.request.query_params.get("category") or "").strip()
        notice_type = (self.request.query_params.get("notice_type") or "").strip()
        status_value = (self.request.query_params.get("status") or "").strip()
        if category:
            queryset = queryset.filter(category__key=category)
        if notice_type:
            queryset = queryset.filter(notice_type=notice_type)
        if status_value:
            queryset = queryset.filter(status=status_value)
        return filter_notices_for_subadmin(self.request.user, tenant, queryset)

    def perform_create(self, serializer):
        self._check_publish(serializer)
        extra = {"tenant": get_current_tenant(self.request)}
        if serializer.validated_data.get("status") == ContentStatus.PUBLISHED:
            extra["published_at"] = timezone.now()
        notice = serializer.save(**extra)
        _publish_notice_attachment(notice)
        index_notice(notice)


class NoticeDetailView(TenantDetailView):
    model = Notice
    serializer_class = NoticeSerializer
    required_permission = {"GET": "notices.create", "PATCH": "notices.create", "PUT": "notices.create", "DELETE": "notices.publish"}
    publish_permission = "notices.publish"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = Notice.objects.for_tenant(tenant).select_related("category", "file_asset").order_by("-published_at", "-created_at")
        return filter_notices_for_subadmin(self.request.user, tenant, queryset)

    def perform_update(self, serializer):
        self._check_publish(serializer)
        extra = {}
        if serializer.validated_data.get("status") == ContentStatus.PUBLISHED:
            extra["published_at"] = timezone.now()
        notice = serializer.save(**extra)
        _publish_notice_attachment(notice)
        index_notice(notice)

    def perform_destroy(self, instance):
        from apps.search.models import SearchIndexEntry
        from apps.search.services import NOTICE_SOURCE

        SearchIndexEntry.objects.filter(
            tenant=instance.tenant, source_type=NOTICE_SOURCE, source_id=instance.id
        ).delete()
        instance.delete()


def _publish_notice_attachment(notice):
    if notice.file_asset_id and notice.status == ContentStatus.PUBLISHED and notice.file_asset.visibility != FileAsset.Visibility.PUBLIC:
        change_asset_visibility(notice.file_asset, FileAsset.Visibility.PUBLIC)


def _publish_gallery_album_files(album):
    for image in album.images.select_related("file_asset"):
        if image.file_asset.visibility != FileAsset.Visibility.PUBLIC:
            change_asset_visibility(image.file_asset, FileAsset.Visibility.PUBLIC)


class GalleryAlbumListCreateView(TenantListCreateView):
    model = GalleryAlbum
    serializer_class = GalleryAlbumSerializer
    required_permission = {"GET": "gallery.manage", "POST": "gallery.manage"}

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = (
            GalleryAlbum.objects.for_tenant(tenant)
            .annotate(image_count=Count("images"))
            .prefetch_related("images__file_asset")
            .order_by("title")
        )
        return filter_gallery_albums_for_subadmin(self.request.user, tenant, queryset)

    def perform_create(self, serializer):
        album = serializer.save(tenant=get_current_tenant(self.request))
        if album.status == ContentStatus.PUBLISHED:
            _publish_gallery_album_files(album)


class GalleryAlbumDetailView(TenantDetailView):
    model = GalleryAlbum
    serializer_class = GalleryAlbumSerializer
    required_permission = {"GET": "gallery.manage", "PATCH": "gallery.manage", "PUT": "gallery.manage", "DELETE": "gallery.manage"}

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = (
            GalleryAlbum.objects.for_tenant(tenant)
            .annotate(image_count=Count("images"))
            .prefetch_related("images__file_asset")
            .order_by("title")
        )
        return filter_gallery_albums_for_subadmin(self.request.user, tenant, queryset)

    def perform_update(self, serializer):
        album = serializer.save()
        if album.status == ContentStatus.PUBLISHED:
            _publish_gallery_album_files(album)


class GalleryImageListCreateView(TenantListCreateView):
    model = GalleryImage
    serializer_class = GalleryImageSerializer
    required_permission = {"GET": "gallery.manage", "POST": "gallery.manage"}
    ordering = "sequence"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = GalleryImage.objects.for_tenant(tenant).select_related("album", "file_asset").order_by("sequence", "created_at")
        album_id = self.request.query_params.get("album")
        if album_id:
            queryset = queryset.filter(album_id=album_id)
        return filter_gallery_images_for_subadmin(self.request.user, tenant, queryset)

    def perform_create(self, serializer):
        serializer.save(tenant=get_current_tenant(self.request))


class GalleryImageDetailView(TenantDetailView):
    model = GalleryImage
    serializer_class = GalleryImageSerializer
    required_permission = {"GET": "gallery.manage", "PATCH": "gallery.manage", "PUT": "gallery.manage", "DELETE": "gallery.manage"}

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = GalleryImage.objects.for_tenant(tenant).select_related("album", "file_asset").order_by("sequence", "created_at")
        return filter_gallery_images_for_subadmin(self.request.user, tenant, queryset)

    def perform_update(self, serializer):
        image = serializer.save()
        mark_file_asset_sample_reviewed(
            image.file_asset,
            self.request.user,
            reason="Sample gallery image caption/order reviewed in gallery manager.",
        )


class ContactDirectoryListCreateView(TenantListCreateView):
    model = ContactDirectoryEntry
    serializer_class = ContactDirectoryEntrySerializer
    required_permission = {"POST": "contact.manage_directory"}
    ordering = "sequence"


class ContactDirectoryDetailView(TenantDetailView):
    model = ContactDirectoryEntry
    serializer_class = ContactDirectoryEntrySerializer
    required_permission = {"PATCH": "contact.manage_directory", "PUT": "contact.manage_directory", "DELETE": "contact.manage_directory"}


class PublicNavigationListCreateView(TenantListCreateView):
    model = PublicNavigationItem
    serializer_class = PublicNavigationItemSerializer
    required_permission = {"GET": "website.navigation.manage", "POST": "website.navigation.manage"}
    ordering = "sequence"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = (
            PublicNavigationItem.objects.for_tenant(tenant)
            .select_related("parent", "page", "document")
            .annotate(child_count=Count("children"))
            .order_by("menu_area", "sequence", "label")
        )
        menu_area = self.request.query_params.get("menu_area")
        parent = self.request.query_params.get("parent")
        if menu_area:
            queryset = queryset.filter(menu_area=menu_area)
        if parent == "root":
            queryset = queryset.filter(parent__isnull=True)
        elif parent:
            queryset = queryset.filter(parent_id=parent)
        return queryset


class PublicNavigationDetailView(TenantDetailView):
    model = PublicNavigationItem
    serializer_class = PublicNavigationItemSerializer
    required_permission = {
        "GET": "website.navigation.manage",
        "PATCH": "website.navigation.manage",
        "PUT": "website.navigation.manage",
        "DELETE": "website.navigation.manage",
    }

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return (
            PublicNavigationItem.objects.for_tenant(tenant)
            .select_related("parent", "page", "document")
            .annotate(child_count=Count("children"))
            .order_by("menu_area", "sequence", "label")
        )


class _PublicTenantView(APIView):
    """Base for public no-login endpoints exposing published content only."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get_tenant(self, tenant_slug):
        return get_public_tenant_or_raise(tenant_slug)



def _record_public_view(request, tenant, *, event_type, public_path: str, source_type: str, source_id=None, source_slug: str = "", title: str = "", metadata=None):
    from apps.public_site.public_urls import tenant_public_url

    record_public_analytics_event(
        tenant=tenant,
        event_type=event_type,
        request=request,
        path=public_path,
        canonical_url=tenant_public_url(tenant, public_path.lstrip("/")),
        source_type=source_type,
        source_id=source_id,
        source_slug=source_slug,
        title=title,
        metadata=metadata or {},
    )

def _file_url(file_asset, *, public_only=True):
    if file_asset is None:
        return ""
    if public_only and file_asset.visibility != FileAsset.Visibility.PUBLIC:
        return ""
    if file_asset.public_url:
        return file_asset.public_url
    if file_asset.storage_path:
        return settings.MEDIA_URL + file_asset.storage_path
    return ""


def _public_theme_payload(tenant):
    theme = tenant_theme_or_defaults(tenant)
    return {
        "primary_color": theme.primary_color,
        "secondary_color": theme.secondary_color,
        "accent_color": theme.accent_color,
        "font_family": theme.font_family,
        "homepage_layout_key": theme.homepage_layout_key,
        "logo_url": _file_url(theme.logo_file),
        "favicon_url": _file_url(theme.favicon_file),
        "custom_css": theme.custom_css,
    }


def _public_settings_payload(tenant):
    tenant_settings = tenant_settings_or_defaults(tenant)
    return {
        "default_language": tenant_settings.default_language,
        "supported_languages": tenant_settings.supported_languages,
        "timezone": tenant_settings.timezone,
        "public_site_enabled": tenant_settings.public_site_enabled,
        "search_enabled": tenant_settings.search_enabled,
    }


def _navigation_payload(tenant):
    from apps.website_config.services import build_navigation_tree

    return build_navigation_tree(tenant, menu_area=PublicNavigationItem.MenuArea.MAIN)


class PublicSiteConfigView(_PublicTenantView):
    def get(self, request, tenant_slug):
        tenant = self.get_tenant(tenant_slug)
        from apps.website_config.services import public_website_payload
        language_code = request.query_params.get("lang")
        website = public_website_payload(tenant, ensure=False)

        payload = {
            "tenant": {
                "slug": tenant.slug,
                "name": tenant.name,
                "short_name": tenant.short_name,
                "institution_type": tenant.institution_type,
                "primary_email": tenant.primary_email,
                "primary_phone": tenant.primary_phone,
                "address": tenant.address,
                "city": tenant.city,
                "state": tenant.state,
                "country": tenant.country,
            },
            "settings": _public_settings_payload(tenant),
            "theme": _public_theme_payload(tenant),
            "website": website,
            "navigation": _navigation_payload(tenant),
            "public_urls": public_url_payload(tenant, request=request),
            "language": {"requested": language_code or website.get("default_language"), "available": website.get("language_options", [])},
        }
        return public_cache_response(payload, max_age=LONG_PUBLIC_CACHE_MAX_AGE)


class PublicHomepageView(_PublicTenantView):
    def get(self, request, tenant_slug):
        tenant = self.get_tenant(tenant_slug)
        from apps.website_config.services import (
            build_navigation_tree,
            footer_payload,
            homepage_sections_payload,
            public_website_payload,
            quick_link_group_payload,
        )

        _record_public_view(request, tenant, event_type=PublicAnalyticsEvent.EventType.PAGE_VIEW, public_path="/", source_type="homepage", title="Homepage")
        payload = {
            "tenant": tenant.slug,
            "website": public_website_payload(tenant, ensure=False),
            "navigation": build_navigation_tree(tenant, menu_area=PublicNavigationItem.MenuArea.MAIN),
            "sections": homepage_sections_payload(tenant, include_inactive=False),
            "quick_link_groups": quick_link_group_payload(tenant, include_inactive=False),
            "footer": footer_payload(tenant, include_inactive=False),
        }
        return public_cache_response(payload)


class PublicPagesView(_PublicTenantView):
    def get(self, request, tenant_slug):
        tenant = self.get_tenant(tenant_slug)
        language_code = request.query_params.get("lang")
        pages = PublicPage.objects.for_tenant(tenant).filter(
            status=ContentStatus.PUBLISHED
        ).order_by("slug")
        from apps.website_config.services import public_page_translation_overlay

        _record_public_view(request, tenant, event_type=PublicAnalyticsEvent.EventType.PAGE_VIEW, public_path="/pages", source_type="public_page_index", title="Pages")
        results = []
        for p in pages:
            overlay = public_page_translation_overlay(tenant, p, language_code, ensure_config=False)
            results.append(
                {
                    "slug": p.slug,
                    "title": overlay["title"],
                    "summary": overlay["summary"],
                    "content_body": overlay["content_body"],
                    "page_type_key": p.page_type_key,
                    "structured_content": overlay["structured_content"],
                    "layout": overlay["layout"],
                    "seo_title": overlay["seo_title"],
                    "seo_description": overlay["seo_description"],
                    "language": {
                        "requested": overlay["language_code"],
                        "default": overlay["default_language"],
                        "is_translated": overlay["is_translated"],
                    },
                }
            )
        return public_cache_response({"tenant": tenant.slug, "results": results})


class PublicPageBySlugView(_PublicTenantView):
    def get(self, request, tenant_slug, slug):
        tenant = self.get_tenant(tenant_slug)
        page = get_object_or_404(
            PublicPage.objects.for_tenant(tenant),
            slug=slug,
            status=ContentStatus.PUBLISHED,
        )
        from apps.website_config.services import localized_structured_page_preview_payload

        _record_public_view(request, tenant, event_type=PublicAnalyticsEvent.EventType.PAGE_VIEW, public_path=f"/pages/{page.slug}", source_type="public_page", source_id=page.id, source_slug=page.slug, title=page.title)
        payload = localized_structured_page_preview_payload(tenant, page, request.query_params.get("lang"), ensure_config=False, ensure_catalog=False)
        return public_cache_response(payload)


class PublicNoticesView(_PublicTenantView):
    def get(self, request, tenant_slug):
        tenant = self.get_tenant(tenant_slug)
        now = timezone.now()
        notices = (
            Notice.objects.for_tenant(tenant)
            .filter(status=ContentStatus.PUBLISHED)
            .exclude(expires_at__lt=now)
            .select_related("category", "file_asset")
            .order_by("-is_urgent", "-published_at")
        )
        category_key = (request.query_params.get("category") or "").strip()
        notice_type = (request.query_params.get("notice_type") or "").strip()
        q = (request.query_params.get("q") or "").strip()
        if category_key:
            notices = notices.filter(category__key=category_key)
        if notice_type:
            notices = notices.filter(notice_type=notice_type)
        if q:
            notices = notices.filter(Q(title__icontains=q) | Q(body__icontains=q) | Q(category__name__icontains=q))
        public_notice_filter = (
            Q(notices__status=ContentStatus.PUBLISHED)
            & (Q(notices__expires_at__isnull=True) | Q(notices__expires_at__gte=now))
        )
        categories = (
            NoticeCategory.objects.for_tenant(tenant)
            .filter(is_active=True, show_in_public_filters=True)
            .annotate(notice_count=Count("notices", filter=public_notice_filter))
            .order_by("sequence", "name")
        )
        _record_public_view(request, tenant, event_type=PublicAnalyticsEvent.EventType.NOTICE_VIEW, public_path="/notices", source_type="notice_index", title="Notices", metadata={"category": category_key, "notice_type": notice_type, "query": q})
        payload = {
            "tenant": tenant.slug,
            "categories": NoticeCategorySerializer(categories, many=True, context={"request": request}).data,
            "results": [
                {
                    "id": str(n.id),
                    "title": n.title,
                    "body": n.body,
                    "notice_type": n.notice_type,
                    "category_key": n.category.key if n.category_id else "",
                    "category_name": n.category.name if n.category_id else "",
                    "is_urgent": n.is_urgent,
                    "show_in_ticker": n.show_in_ticker,
                    "published_at": n.published_at,
                    "expires_at": n.expires_at,
                    "file_name": n.file_asset.original_filename if n.file_asset_id else "",
                    "file_url": _file_url(n.file_asset) if n.file_asset_id else "",
                }
                for n in notices[:100]
            ],
        }
        return public_cache_response(payload)


class PublicGalleryView(_PublicTenantView):
    def get(self, request, tenant_slug):
        tenant = self.get_tenant(tenant_slug)
        albums = (
            GalleryAlbum.objects.for_tenant(tenant)
            .filter(status=ContentStatus.PUBLISHED)
            .prefetch_related("images__file_asset")
            .order_by("title")
        )

        _record_public_view(request, tenant, event_type=PublicAnalyticsEvent.EventType.GALLERY_VIEW, public_path="/gallery", source_type="gallery_index", title="Gallery")
        results = []
        for album in albums:
            images = []
            for image in album.images.all():
                if image.file_asset.visibility != FileAsset.Visibility.PUBLIC:
                    continue
                alt_text = image.caption.strip() or album.title
                images.append(
                    {
                        "id": str(image.id),
                        "caption": image.caption,
                        "sequence": image.sequence,
                        "file_name": image.file_asset.original_filename,
                        "url": _file_url(image.file_asset),
                        "alt_text": alt_text,
                        "alt_text_missing": not bool(image.caption.strip()),
                    }
                )
            results.append(
                {
                    "id": str(album.id),
                    "title": album.title,
                    "slug": album.slug,
                    "description": album.description,
                    "image_count": len(images),
                    "images": images,
                }
            )

        return public_cache_response({"tenant": tenant.slug, "results": results})


class PublicContactView(_PublicTenantView):
    def get(self, request, tenant_slug):
        tenant = self.get_tenant(tenant_slug)
        entries = ContactDirectoryEntry.objects.for_tenant(tenant).order_by("sequence")
        _record_public_view(request, tenant, event_type=PublicAnalyticsEvent.EventType.CONTACT_VIEW, public_path="/contact", source_type="contact", title="Contact")
        address_display = ", ".join(
            value for value in [tenant.address, tenant.city, tenant.state, tenant.country] if value
        )
        payload = {
            "tenant": tenant.slug,
            "institution": {
                "name": tenant.name,
                "email": tenant.primary_email,
                "phone": tenant.primary_phone,
                "address": tenant.address,
                "city": tenant.city,
                "state": tenant.state,
                "country": tenant.country,
                "address_display": address_display,
            },
            "directory": [
                {
                    "name": e.name,
                    "designation": e.designation,
                    "department": e.department_name,
                    "phone": e.phone,
                    "email": e.email,
                }
                for e in entries
            ],
        }
        return public_cache_response(payload, max_age=LONG_PUBLIC_CACHE_MAX_AGE)


class PublicHostResolveView(APIView):
    """Resolve a verified public host to the tenant slug for frontend rewrites."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        raw_host = request.query_params.get("host") or request.headers.get("X-Public-Host") or request.headers.get("X-Forwarded-Host") or request.get_host()
        context = resolve_public_host(raw_host)
        if context is None:
            return Response({"detail": "No active institution website is mapped to this host."}, status=404)
        tenant = context.tenant
        return public_cache_response(
            {
                "host": raw_host,
                "tenant": {
                    "slug": tenant.slug,
                    "name": tenant.name,
                    "institution_type": tenant.institution_type,
                },
                "route_strategy": context.route_strategy,
                "route_prefix": context.route_prefix,
                "canonical_base_url": context.base_url,
            },
            max_age=300,
        )


class PublicRobotsTxtView(_PublicTenantView):
    def get(self, request, tenant_slug):
        content, x_robots_tag = public_robots_txt(tenant_slug, request=request)
        response = HttpResponse(content, content_type="text/plain; charset=utf-8")
        response["X-Robots-Tag"] = x_robots_tag
        response["Cache-Control"] = "public, max-age=300, stale-while-revalidate=600"
        response["Vary"] = "Host"
        return response


class PublicSitemapXmlView(_PublicTenantView):
    def get(self, request, tenant_slug):
        response = HttpResponse(public_sitemap_xml(tenant_slug, request=request), content_type="application/xml; charset=utf-8")
        response["Cache-Control"] = "public, max-age=300, stale-while-revalidate=600"
        response["Vary"] = "Host"
        return response
