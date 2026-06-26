from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.text import slugify
from rest_framework import serializers

from apps.documents.models import FileAsset
from apps.documents.services import change_asset_visibility
from apps.tenants.middleware import get_current_tenant
from apps.accounts.subadmin_access import assert_file_asset_in_subadmin_scope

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


def _normalise_public_page_slug(value, title):
    candidate = str(value or "").strip() or str(title or "").strip()
    cleaned = slugify(candidate)[:128].strip("-")
    if not cleaned:
        raise serializers.ValidationError("Enter a page slug or a title that can be converted into a URL slug.")
    return cleaned


def _validate_public_page_slug_unique(*, tenant, slug, instance=None):
    if tenant is None or not slug:
        return
    queryset = PublicPage.objects.for_tenant(tenant).filter(slug=slug)
    if instance is not None and instance.pk:
        queryset = queryset.exclude(pk=instance.pk)
    if queryset.exists():
        raise serializers.ValidationError({"slug": "A page with this slug already exists for this institution. Choose another slug."})

class PublicPageSerializer(serializers.ModelSerializer):
    slug = serializers.SlugField(max_length=128, required=False, allow_blank=True)
    page_readiness = serializers.SerializerMethodField()

    class Meta:
        model = PublicPage
        fields = [
            "id", "slug", "title", "summary", "page_type_key", "content_body",
            "structured_content", "layout", "status", "seo_title", "seo_description",
            "published_at", "page_readiness", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "published_at", "page_readiness", "created_at", "updated_at"]

    def get_page_readiness(self, obj):
        from apps.website_config.services import validate_structured_page_fields

        return validate_structured_page_fields(
            obj.page_type_key,
            obj.structured_content or {},
            content_body=obj.content_body or "",
            ensure_catalog=False,
        )

    def validate(self, attrs):
        from apps.website_config.services import validate_structured_page_fields

        page_type_key = attrs.get("page_type_key", getattr(self.instance, "page_type_key", "generic_page"))
        structured_content = attrs.get("structured_content", getattr(self.instance, "structured_content", {}) or {})
        content_body = attrs.get("content_body", getattr(self.instance, "content_body", "") or "")
        status_value = attrs.get("status", getattr(self.instance, "status", ContentStatus.DRAFT))
        title = attrs.get("title", getattr(self.instance, "title", ""))

        tenant = get_current_tenant(self.context.get("request")) if self.context.get("request") else getattr(self.instance, "tenant", None)
        if self.instance is None or "slug" in attrs or not getattr(self.instance, "slug", ""):
            attrs["slug"] = _normalise_public_page_slug(attrs.get("slug"), title)
        _validate_public_page_slug_unique(tenant=tenant, slug=attrs.get("slug", getattr(self.instance, "slug", "")), instance=self.instance)

        if not isinstance(structured_content, dict):
            raise serializers.ValidationError({"structured_content": "Structured content must be a JSON object."})
        layout = attrs.get("layout", getattr(self.instance, "layout", {}) or {})
        if not isinstance(layout, dict):
            raise serializers.ValidationError({"layout": "Layout must be a JSON object."})

        readiness = validate_structured_page_fields(page_type_key, structured_content, content_body=content_body)
        if status_value == ContentStatus.PUBLISHED and not readiness["publish_ready"]:
            raise serializers.ValidationError({"page_readiness": readiness})
        return attrs


class NoticeCategorySerializer(serializers.ModelSerializer):
    notice_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = NoticeCategory
        fields = [
            "id", "key", "name", "description", "audience", "show_in_public_filters",
            "sequence", "is_active", "notice_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "notice_count", "created_at", "updated_at"]


class NoticeSerializer(serializers.ModelSerializer):
    category_key = serializers.CharField(source="category.key", read_only=True, allow_null=True)
    category_name = serializers.CharField(source="category.name", read_only=True, allow_null=True)
    file_name = serializers.CharField(source="file_asset.original_filename", read_only=True)
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = Notice
        fields = [
            "id", "title", "body", "notice_type", "category", "category_key", "category_name",
            "status", "is_urgent", "show_in_ticker",
            "published_at", "expires_at", "file_asset", "file_name", "file_url", "created_at",
        ]
        read_only_fields = ["id", "published_at", "category_key", "category_name", "file_name", "file_url", "created_at"]

    def get_file_url(self, obj):
        if not obj.file_asset_id or obj.file_asset.visibility != FileAsset.Visibility.PUBLIC:
            return None
        request = self.context.get("request")
        url = settings.MEDIA_URL + obj.file_asset.storage_path
        return request.build_absolute_uri(url) if request is not None else url

    def validate_category(self, category):
        tenant = get_current_tenant(self.context.get("request")) if self.context.get("request") else None
        if category is not None and tenant is not None and category.tenant_id != tenant.id:
            raise serializers.ValidationError("Category not found for this institution.")
        return category

    def validate_file_asset(self, file_asset):
        tenant = get_current_tenant(self.context.get("request")) if self.context.get("request") else None
        if file_asset is not None and tenant is not None and file_asset.tenant_id not in (tenant.id, None):
            raise serializers.ValidationError("File not found for this institution.")
        request = self.context.get("request")
        if file_asset is not None and tenant is not None and request is not None:
            try:
                assert_file_asset_in_subadmin_scope(request.user, tenant, file_asset)
            except Exception as exc:
                raise serializers.ValidationError(str(exc))
        return file_asset

    def validate(self, attrs):
        tenant = get_current_tenant(self.context.get("request")) if self.context.get("request") else None
        instance = self.instance or Notice(tenant=tenant)
        for key, value in attrs.items():
            setattr(instance, key, value)
        try:
            instance.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages)
        return attrs


class GalleryImageSerializer(serializers.ModelSerializer):
    album_title = serializers.CharField(source="album.title", read_only=True)
    file_name = serializers.CharField(source="file_asset.original_filename", read_only=True)
    file_mime_type = serializers.CharField(source="file_asset.mime_type", read_only=True)
    file_visibility = serializers.CharField(source="file_asset.visibility", read_only=True)
    file_url = serializers.SerializerMethodField()
    local_admin_url = serializers.SerializerMethodField()

    class Meta:
        model = GalleryImage
        fields = [
            "id", "album", "album_title", "file_asset", "file_name", "file_mime_type",
            "file_visibility", "file_url", "local_admin_url", "caption", "sequence", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "album_title", "file_name", "file_mime_type", "file_visibility",
            "file_url", "local_admin_url", "created_at", "updated_at",
        ]

    def get_file_url(self, obj):
        if not obj.file_asset_id or obj.file_asset.visibility != FileAsset.Visibility.PUBLIC:
            return None
        request = self.context.get("request")
        url = settings.MEDIA_URL + obj.file_asset.storage_path
        return request.build_absolute_uri(url) if request is not None else url

    def get_local_admin_url(self, obj):
        if not obj.file_asset_id:
            return None
        request = self.context.get("request")
        url = obj.file_asset.local_admin_url
        if not url:
            return None
        return request.build_absolute_uri(url) if request is not None else url

    def validate(self, attrs):
        tenant = get_current_tenant(self.context.get("request")) if self.context.get("request") else None
        album = attrs.get("album") or getattr(self.instance, "album", None)
        file_asset = attrs.get("file_asset") or getattr(self.instance, "file_asset", None)

        if tenant is not None:
            if album is not None and album.tenant_id != tenant.id:
                raise serializers.ValidationError({"album": "Album not found for this institution."})
            if file_asset is not None and file_asset.tenant_id not in (tenant.id, None):
                raise serializers.ValidationError({"file_asset": "File not found for this institution."})
            request = self.context.get("request")
            if file_asset is not None and request is not None:
                try:
                    assert_file_asset_in_subadmin_scope(request.user, tenant, file_asset)
                except Exception as exc:
                    raise serializers.ValidationError({"file_asset": str(exc)})
        return attrs

    def create(self, validated_data):
        image = super().create(validated_data)
        self._make_public_if_needed(image)
        return image

    def update(self, instance, validated_data):
        image = super().update(instance, validated_data)
        self._make_public_if_needed(image)
        return image

    def _make_public_if_needed(self, image):
        # A published gallery album is public content. Its image assets must be
        # public too; otherwise the public page would contain inaccessible media.
        if image.album.status == ContentStatus.PUBLISHED and image.file_asset.visibility != FileAsset.Visibility.PUBLIC:
            change_asset_visibility(image.file_asset, FileAsset.Visibility.PUBLIC)


class GalleryAlbumSerializer(serializers.ModelSerializer):
    image_count = serializers.IntegerField(read_only=True)
    images = GalleryImageSerializer(many=True, read_only=True)

    class Meta:
        model = GalleryAlbum
        fields = [
            "id", "title", "slug", "description", "status", "image_count", "images", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "image_count", "images", "created_at", "updated_at"]


class ContactDirectoryEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactDirectoryEntry
        fields = ["id", "name", "designation", "department_name", "phone", "email", "sequence"]
        read_only_fields = ["id"]


class PublicNavigationItemSerializer(serializers.ModelSerializer):
    parent_label = serializers.CharField(source="parent.label", read_only=True)
    page_title = serializers.CharField(source="page.title", read_only=True)
    document_name = serializers.CharField(source="document.original_filename", read_only=True)
    child_count = serializers.SerializerMethodField()

    class Meta:
        model = PublicNavigationItem
        fields = [
            "id", "parent", "parent_label", "menu_area", "label", "label_i18n", "url",
            "page", "page_title", "document", "document_name", "link_type", "icon_key",
            "audience", "module_dependency", "permission_visibility", "sequence", "is_active",
            "opens_new_tab", "starts_at", "ends_at", "child_count", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "parent_label", "page_title", "document_name", "child_count", "created_at", "updated_at",
        ]

    def get_child_count(self, obj):
        value = getattr(obj, "child_count", None)
        if value is not None:
            return value
        return obj.children.count() if obj.pk else 0

    def validate(self, attrs):
        tenant = get_current_tenant(self.context.get("request")) if self.context.get("request") else None
        instance = self.instance or PublicNavigationItem(tenant=tenant)
        for key, value in attrs.items():
            setattr(instance, key, value)
        try:
            instance.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages)
        return attrs
