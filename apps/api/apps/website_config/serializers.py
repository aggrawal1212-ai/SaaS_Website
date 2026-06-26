from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from django.utils.text import slugify

from apps.tenants.middleware import get_current_tenant
from apps.accounts.subadmin_access import assert_file_asset_in_subadmin_scope
from apps.documents.models import FileAsset
from apps.public_site.models import ContentStatus as PublicContentStatus, PublicPage
from apps.public_site.serializers import PublicNavigationItemSerializer

from .services import (
    assert_valid_homepage_section_config,
    page_workflow_state,
    structured_page_preview_payload,
    validate_homepage_section_config,
    validate_structured_page_fields,
)

from .models import (
    ContentTranslation,
    ContentVersion,
    FooterColumn,
    FooterLink,
    HomepageSection,
    PageTypeCatalog,
    PublicLinkGroup,
    PublicPageTemplateField,
    PublicQuickLink,
    ReusableContentBlock,
    WebsiteConfig,
    WebsiteTemplatePreset,
    ContentStatus,
)


class WebsiteConfigSerializer(serializers.ModelSerializer):
    tenant_slug = serializers.CharField(source="tenant.slug", read_only=True)

    class Meta:
        model = WebsiteConfig
        fields = [
            "id", "tenant_slug", "site_title", "tagline", "default_template_key", "homepage_template_key",
            "header_variant", "footer_variant", "default_language", "enabled_languages",
            "enable_language_switch", "enable_notice_ticker", "enable_admission_alert", "enable_search",
            "enable_accessibility_toolbar", "enable_dark_mode_toggle", "enable_breadcrumbs",
            "enable_public_login_links", "maintenance_mode", "maintenance_message", "robots_policy",
            "homepage_meta_title", "homepage_meta_description", "custom_css_limited",
            "custom_head_scripts_disabled_locally", "sample_content_metadata", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "tenant_slug", "custom_head_scripts_disabled_locally", "sample_content_metadata", "created_at", "updated_at"]

    def validate(self, attrs):
        instance = self.instance or WebsiteConfig()
        for key, value in attrs.items():
            setattr(instance, key, value)
        try:
            instance.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages)
        return attrs


class WebsiteTemplatePresetSerializer(serializers.ModelSerializer):
    class Meta:
        model = WebsiteTemplatePreset
        fields = [
            "id", "key", "name", "institution_type", "description", "default_theme",
            "default_navigation", "default_homepage_sections", "default_footer",
            "default_page_types", "is_system", "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class WebsiteTemplatePresetApplySerializer(serializers.Serializer):
    preset_key = serializers.SlugField(max_length=64)
    force_update_existing = serializers.BooleanField(default=False)


class WebsiteTemplatePresetPreviewSerializer(serializers.Serializer):
    key = serializers.CharField()
    name = serializers.CharField()
    institution_type = serializers.CharField()
    description = serializers.CharField()
    theme = serializers.JSONField()
    navigation = serializers.JSONField()
    homepage_sections = serializers.JSONField()
    footer = serializers.JSONField()
    page_types = serializers.ListField(child=serializers.CharField())
    record_counts = serializers.JSONField()


class NavigationReorderItemSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    parent = serializers.UUIDField(allow_null=True, required=False)
    menu_area = serializers.CharField(max_length=32, required=False)
    sequence = serializers.IntegerField(min_value=0)


class NavigationReorderSerializer(serializers.Serializer):
    items = NavigationReorderItemSerializer(many=True)


class HomepageSectionReorderItemSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    sequence = serializers.IntegerField(min_value=0)
    is_active = serializers.BooleanField(required=False)


class HomepageSectionReorderSerializer(serializers.Serializer):
    items = HomepageSectionReorderItemSerializer(many=True)


class HomepageSectionSerializer(serializers.ModelSerializer):
    validation = serializers.SerializerMethodField()

    class Meta:
        model = HomepageSection
        fields = [
            "id", "section_key", "title", "subtitle", "section_type", "source_type", "source_query",
            "content", "layout", "style", "sequence", "is_active", "visibility_rule",
            "starts_at", "ends_at", "validation", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "validation", "created_at", "updated_at"]

    def get_validation(self, obj):
        return validate_homepage_section_config(obj)

    def validate(self, attrs):
        instance = self.instance or HomepageSection(tenant=get_current_tenant(self.context.get("request")))
        for key, value in attrs.items():
            setattr(instance, key, value)
        try:
            instance.clean()
            assert_valid_homepage_section_config(instance)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages)
        return attrs


class FooterColumnSerializer(serializers.ModelSerializer):
    link_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = FooterColumn
        fields = ["id", "title", "sequence", "is_active", "link_count", "created_at", "updated_at"]
        read_only_fields = ["id", "link_count", "created_at", "updated_at"]


class FooterLinkSerializer(serializers.ModelSerializer):
    column_title = serializers.CharField(source="column.title", read_only=True)
    page_title = serializers.CharField(source="page.title", read_only=True)
    document_name = serializers.CharField(source="document.original_filename", read_only=True)

    class Meta:
        model = FooterLink
        fields = [
            "id", "column", "column_title", "label", "url", "link_type", "page", "page_title",
            "document", "document_name", "sequence", "opens_new_tab", "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "column_title", "page_title", "document_name", "created_at", "updated_at"]

    def validate(self, attrs):
        tenant = get_current_tenant(self.context.get("request")) if self.context.get("request") else None
        instance = self.instance or FooterLink(tenant=tenant)
        for key, value in attrs.items():
            setattr(instance, key, value)
        try:
            instance.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages)
        return attrs


class PublicQuickLinkSerializer(serializers.ModelSerializer):
    group_name = serializers.CharField(source="group.name", read_only=True)
    group_area = serializers.CharField(source="group.area", read_only=True)

    class Meta:
        model = PublicQuickLink
        fields = [
            "id", "group", "group_name", "group_area", "label", "url", "icon_key", "module_dependency",
            "sequence", "starts_at", "ends_at", "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "group_name", "group_area", "created_at", "updated_at"]

    def validate(self, attrs):
        tenant = get_current_tenant(self.context.get("request")) if self.context.get("request") else None
        instance = self.instance or PublicQuickLink(tenant=tenant)
        for key, value in attrs.items():
            setattr(instance, key, value)
        try:
            instance.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages)
        return attrs


class PublicLinkGroupSerializer(serializers.ModelSerializer):
    link_count = serializers.IntegerField(read_only=True)
    links = PublicQuickLinkSerializer(many=True, read_only=True)

    class Meta:
        model = PublicLinkGroup
        fields = [
            "id", "name", "area", "audience", "sequence", "is_active", "link_count", "links", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "link_count", "links", "created_at", "updated_at"]


class PublicPageTemplateFieldSerializer(serializers.ModelSerializer):
    page_type_key = serializers.CharField(source="page_type.key", read_only=True)

    class Meta:
        model = PublicPageTemplateField
        fields = [
            "id", "page_type", "page_type_key", "field_key", "label", "field_type", "required",
            "help_text", "validation", "sequence", "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "page_type_key", "created_at", "updated_at"]


class PageTypeCatalogSerializer(serializers.ModelSerializer):
    fields = PublicPageTemplateFieldSerializer(many=True, read_only=True)

    class Meta:
        model = PageTypeCatalog
        fields = [
            "id", "key", "name", "description", "is_system", "is_active", "default_template_key",
            "requires_approval", "fields", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "fields", "created_at", "updated_at"]


class ContentVersionSerializer(serializers.ModelSerializer):
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)
    published_by_email = serializers.EmailField(source="published_by.email", read_only=True)
    object_title = serializers.SerializerMethodField()

    def get_object_title(self, obj):
        if obj.content_type != "public_page":
            return ""
        tenant = get_current_tenant(self.context.get("request")) if self.context.get("request") else None
        if tenant is None:
            return ""
        page = PublicPage.objects.for_tenant(tenant).filter(id=obj.object_id).first()
        return page.title if page else (obj.snapshot or {}).get("title", "")

    class Meta:
        model = ContentVersion
        fields = [
            "id", "content_type", "object_id", "object_title", "version_number", "snapshot", "status", "change_summary",
            "created_by_email", "published_by_email", "published_at", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "object_title", "created_by_email", "published_by_email", "created_at", "updated_at"]


class ContentTranslationSerializer(serializers.ModelSerializer):
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)
    reviewed_by_email = serializers.EmailField(source="reviewed_by.email", read_only=True)
    published_by_email = serializers.EmailField(source="published_by.email", read_only=True)

    class Meta:
        model = ContentTranslation
        fields = [
            "id", "content_type", "object_id", "language_code", "translated_title", "translated_summary",
            "translated_body", "translated_json", "status", "version_number", "created_by_email",
            "reviewed_by_email", "published_by_email", "published_at", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "created_by_email", "reviewed_by_email", "published_by_email", "created_at", "updated_at",
        ]


class WebsiteMediaAssetSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    is_image = serializers.SerializerMethodField()
    is_public_safe = serializers.SerializerMethodField()

    class Meta:
        model = FileAsset
        fields = [
            "id", "original_filename", "mime_type", "size_bytes", "visibility",
            "storage_path", "url", "is_image", "is_public_safe", "metadata", "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_url(self, obj):
        if obj.visibility != FileAsset.Visibility.PUBLIC or not obj.storage_path:
            return None
        request = self.context.get("request")
        url = obj.public_url
        return request.build_absolute_uri(url) if request is not None and url else url

    def get_is_image(self, obj):
        return bool((obj.mime_type or "").startswith("image/"))

    def get_is_public_safe(self, obj):
        return obj.visibility == FileAsset.Visibility.PUBLIC and bool(obj.storage_path)


class ReusableContentBlockSerializer(serializers.ModelSerializer):
    linked_assets = serializers.PrimaryKeyRelatedField(queryset=FileAsset.objects.all(), many=True, required=False)
    linked_asset_details = WebsiteMediaAssetSerializer(source="linked_assets", many=True, read_only=True)
    validation = serializers.SerializerMethodField()

    class Meta:
        model = ReusableContentBlock
        fields = [
            "id", "block_key", "title", "block_type", "summary", "content", "style",
            "status", "is_active", "linked_assets", "linked_asset_details", "validation",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "linked_asset_details", "validation", "created_at", "updated_at"]

    def get_validation(self, obj):
        from .services import validate_reusable_content_block

        return validate_reusable_content_block(obj)

    def validate_linked_assets(self, value):
        tenant = get_current_tenant(self.context.get("request")) if self.context.get("request") else None
        if tenant is None:
            return value
        invalid = [asset.original_filename for asset in value if asset.tenant_id not in (tenant.id, None)]
        if invalid:
            raise serializers.ValidationError("Linked assets must belong to this institution.")
        request = self.context.get("request")
        if request is not None:
            for asset in value:
                try:
                    assert_file_asset_in_subadmin_scope(request.user, tenant, asset)
                except Exception as exc:
                    raise serializers.ValidationError(str(exc))
        return value

    def validate(self, attrs):
        tenant = get_current_tenant(self.context.get("request")) if self.context.get("request") else None
        instance = self.instance or ReusableContentBlock(tenant=tenant)
        for key, value in attrs.items():
            if key != "linked_assets":
                setattr(instance, key, value)
        try:
            instance.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages)
        return attrs




def _normalise_structured_page_slug(value, title):
    candidate = str(value or "").strip() or str(title or "").strip()
    cleaned = slugify(candidate)[:128].strip("-")
    if not cleaned:
        raise serializers.ValidationError("Enter a page slug or a title that can be converted into a URL slug.")
    return cleaned


def _validate_structured_page_slug_unique(*, tenant, slug, instance=None):
    if tenant is None or not slug:
        return
    queryset = PublicPage.objects.for_tenant(tenant).filter(slug=slug)
    if instance is not None and instance.pk:
        queryset = queryset.exclude(pk=instance.pk)
    if queryset.exists():
        raise serializers.ValidationError({"slug": "A page with this slug already exists for this institution. Choose another slug."})

class StructuredPageValidateSerializer(serializers.Serializer):
    page_type_key = serializers.SlugField(max_length=64, default="generic_page")
    structured_content = serializers.JSONField(required=False, default=dict)
    content_body = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_structured_content(self, value):
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError("Structured content must be a JSON object.")
        return value


class WebsiteStructuredPageSerializer(serializers.ModelSerializer):
    slug = serializers.SlugField(max_length=128, required=False, allow_blank=True)
    page_readiness = serializers.SerializerMethodField()
    workflow_state = serializers.SerializerMethodField()
    public_url = serializers.SerializerMethodField()

    class Meta:
        model = PublicPage
        fields = [
            "id", "slug", "title", "summary", "page_type_key", "content_body",
            "structured_content", "layout", "status", "seo_title", "seo_description",
            "published_at", "page_readiness", "workflow_state", "public_url", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "published_at", "page_readiness", "workflow_state", "public_url", "created_at", "updated_at"]

    def get_page_readiness(self, obj):
        return validate_structured_page_fields(
            obj.page_type_key,
            obj.structured_content or {},
            content_body=obj.content_body or "",
            tenant=obj.tenant if obj.tenant_id else None,
            require_public_media=obj.status == PublicContentStatus.PUBLISHED,
            ensure_catalog=False,
        )

    def get_workflow_state(self, obj):
        if not obj.tenant_id:
            return {"latest_status": "not_submitted"}
        return page_workflow_state(obj.tenant, obj)

    def get_public_url(self, obj):
        return f"/{obj.tenant.slug}/pages/{obj.slug}" if obj.tenant_id else f"/pages/{obj.slug}"

    def validate(self, attrs):
        page_type_key = attrs.get("page_type_key", getattr(self.instance, "page_type_key", "generic_page"))
        structured_content = attrs.get("structured_content", getattr(self.instance, "structured_content", {}) or {})
        content_body = attrs.get("content_body", getattr(self.instance, "content_body", "") or "")
        status_value = attrs.get("status", getattr(self.instance, "status", PublicContentStatus.DRAFT))
        layout = attrs.get("layout", getattr(self.instance, "layout", {}) or {})
        title = attrs.get("title", getattr(self.instance, "title", ""))

        if not isinstance(structured_content, dict):
            raise serializers.ValidationError({"structured_content": "Structured content must be a JSON object."})
        if not isinstance(layout, dict):
            raise serializers.ValidationError({"layout": "Layout must be a JSON object."})

        tenant = self.instance.tenant if self.instance is not None and self.instance.tenant_id else get_current_tenant(self.context.get("request")) if self.context.get("request") else None
        if self.instance is None or "slug" in attrs or not getattr(self.instance, "slug", ""):
            attrs["slug"] = _normalise_structured_page_slug(attrs.get("slug"), title)
        _validate_structured_page_slug_unique(tenant=tenant, slug=attrs.get("slug", getattr(self.instance, "slug", "")), instance=self.instance)

        readiness = validate_structured_page_fields(
            page_type_key,
            structured_content,
            content_body=content_body,
            tenant=tenant,
            require_public_media=status_value == PublicContentStatus.PUBLISHED,
        )
        if status_value == PublicContentStatus.PUBLISHED and not readiness["publish_ready"]:
            raise serializers.ValidationError({"page_readiness": readiness})
        return attrs


class StructuredPagePreviewSerializer(serializers.Serializer):
    tenant = serializers.CharField()
    page = serializers.JSONField()
    schema = serializers.JSONField()
    validation = serializers.JSONField()
    rendered_blocks = serializers.JSONField()


class ContentWorkflowActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=[
            ("submit_for_review", "Submit for review"),
            ("approve", "Approve"),
            ("request_changes", "Request changes"),
            ("publish_approved", "Publish approved version"),
            ("archive", "Archive"),
        ]
    )
    change_summary = serializers.CharField(required=False, allow_blank=True, default="")


class WebsiteReviewQueueSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[
            (ContentStatus.UNDER_REVIEW, "Under review"),
            (ContentStatus.CHANGES_REQUESTED, "Changes requested"),
            (ContentStatus.APPROVED, "Approved"),
            (ContentStatus.PUBLISHED, "Published"),
        ],
        required=False,
    )
