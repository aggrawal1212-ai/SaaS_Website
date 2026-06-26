from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.views import TenantDetailView, TenantListCreateView
from apps.rbac.permissions import HasTenantPermission, IsPlatformStaff
from apps.accounts.subadmin_access import filter_file_assets_for_subadmin, filter_pages_for_subadmin, subadmin_runtime_scope_payload
from apps.tenants.middleware import get_current_tenant
from apps.audit.services import audit_snapshot, record
from apps.documents.models import FileAsset
from apps.public_site.models import ContentStatus as PublicContentStatus, PublicNavigationItem, PublicPage
from apps.public_site.serializers import PublicNavigationItemSerializer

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
    WebsiteTemplatePreset,
)
from .serializers import (
    ContentTranslationSerializer,
    ContentVersionSerializer,
    ContentWorkflowActionSerializer,
    FooterColumnSerializer,
    FooterLinkSerializer,
    HomepageSectionReorderSerializer,
    HomepageSectionSerializer,
    NavigationReorderSerializer,
    PageTypeCatalogSerializer,
    ReusableContentBlockSerializer,
    StructuredPageValidateSerializer,
    WebsiteReviewQueueSerializer,
    WebsiteMediaAssetSerializer,
    WebsiteStructuredPageSerializer,
    PublicLinkGroupSerializer,
    PublicPageTemplateFieldSerializer,
    PublicQuickLinkSerializer,
    WebsiteConfigSerializer,
    WebsiteTemplatePresetApplySerializer,
    WebsiteTemplatePresetSerializer,
)
from .services import (
    apply_preset_to_tenant,
    broken_link_report,
    builder_preview_payload,
    build_navigation_tree,
    ensure_page_type_catalog,
    ensure_system_presets,
    ensure_website_config,
    homepage_readiness_report,
    homepage_section_editor_catalog,
    homepage_visual_preview_payload,
    preset_preview_payload,
    structured_page_preview_payload,
    page_publish_check_payload,
    publish_page_after_checks,
    validate_structured_page_fields,
    reusable_content_block_payload,
    run_page_workflow_action,
    WEBSITE_PAGE_CONTENT_TYPE,
    website_review_queue,
    compliance_page_matrix,
    website_accessibility_audit,
    website_health,
    website_localization_summary,
    website_launch_center_payload,
    apply_launch_action,
    website_onboarding_checklist,
    website_overview,
    website_phase1_handoff_summary,
    website_publish_readiness,
    public_operations_readiness,
)
from .academic_features import (
    academic_feature_catalog_payload,
    feature_selection_preview,
    generate_academic_website_features,
)
from .setup_wizard import (
    apply_setup_wizard,
    setup_wizard_catalog_payload,
    setup_wizard_plan,
)
from .link_builder import link_builder_catalog_payload
from .branding import apply_branding_payload, branding_catalog_payload, branding_preview_payload, branding_readiness_payload
from .sample_guidance import mark_homepage_section_sample_reviewed, mark_public_page_sample_reviewed, mark_sample_content_group_reviewed
from .pilot_readiness import local_pilot_readiness_report


class WebsiteAuditMixin:
    """Generic audit recorder for tenant-scoped website-builder CRUD screens."""

    audit_action_prefix = "website.object"
    audit_snapshot_fields = None

    def _audit_snapshot(self, instance):
        return audit_snapshot(instance, fields=self.audit_snapshot_fields)

    def _fresh_audit_snapshot(self, instance):
        if getattr(instance, "pk", None):
            try:
                instance = instance.__class__._default_manager.get(pk=instance.pk)
            except instance.__class__.DoesNotExist:
                pass
        return self._audit_snapshot(instance)

    def perform_create(self, serializer):
        super().perform_create(serializer)
        instance = serializer.instance
        record(
            f"{self.audit_action_prefix}.created",
            tenant=get_current_tenant(self.request),
            actor=self.request.user,
            obj=instance,
            after=self._audit_snapshot(instance),
            request=self.request,
        )

    def perform_update(self, serializer):
        before = self._fresh_audit_snapshot(serializer.instance)
        super().perform_update(serializer)
        instance = serializer.instance
        record(
            f"{self.audit_action_prefix}.updated",
            tenant=get_current_tenant(self.request),
            actor=self.request.user,
            obj=instance,
            before=before,
            after=self._audit_snapshot(instance),
            request=self.request,
        )

    def perform_destroy(self, instance):
        before = self._audit_snapshot(instance)
        super().perform_destroy(instance)
        record(
            f"{self.audit_action_prefix}.deleted",
            tenant=get_current_tenant(self.request),
            actor=self.request.user,
            obj=instance,
            before=before,
            after={**before, "deleted": True},
            request=self.request,
        )


def _website_config_snapshot(config):
    return audit_snapshot(
        config,
        fields=[
            "id", "site_title", "tagline", "default_template_key", "homepage_template_key",
            "header_variant", "footer_variant", "default_language", "enabled_languages",
            "enable_language_switch", "enable_notice_ticker", "enable_search",
            "enable_accessibility_toolbar", "enable_dark_mode_toggle", "enable_breadcrumbs",
            "maintenance_mode", "maintenance_message", "robots_policy",
            "homepage_meta_title", "homepage_meta_description", "updated_at",
        ],
    )


def _visible_public_page_ids_for_user(user, tenant):
    """Return the public-page UUIDs this dashboard user may see/edit.

    Master Admins and unrestricted staff receive all tenant pages. Selected-page
    sub-admins receive only their assigned pages. This helper is intentionally
    used by page-adjacent records such as versions/translations so object-level
    scoping cannot be bypassed through generic content endpoints.
    """

    return filter_pages_for_subadmin(
        user,
        tenant,
        PublicPage.objects.for_tenant(tenant),
    ).values_list("id", flat=True)


def _scope_page_related_queryset_for_user(queryset, user, tenant):
    visible_page_ids = _visible_public_page_ids_for_user(user, tenant)
    return queryset.filter(
        Q(content_type=WEBSITE_PAGE_CONTENT_TYPE, object_id__in=visible_page_ids)
        | ~Q(content_type=WEBSITE_PAGE_CONTENT_TYPE)
    )


def _assert_public_page_visible_for_user(user, tenant, object_id):
    return get_object_or_404(
        filter_pages_for_subadmin(user, tenant, PublicPage.objects.for_tenant(tenant)),
        id=object_id,
    )




class PlatformLocalPilotReadinessView(APIView):
    """Read-only platform-staff report for local pilot demonstration readiness.

    This endpoint mirrors the management command used in local acceptance. It
    never creates sample tenants, never applies blueprints, and never mutates
    read/report state.
    """

    permission_classes = [IsPlatformStaff]

    def get(self, request):
        return Response(local_pilot_readiness_report(), status=status.HTTP_200_OK)


class WebsiteSampleContentReviewSerializer(serializers.Serializer):
    group_key = serializers.ChoiceField(choices=["pages", "homepage_sections", "documents", "gallery", "all"])
    item_ids = serializers.ListField(child=serializers.UUIDField(), required=False, allow_empty=True)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=500)


class WebsiteSampleContentReviewActionView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "website.configure"}

    def post(self, request):
        serializer = WebsiteSampleContentReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tenant = get_current_tenant(request)
        try:
            result = mark_sample_content_group_reviewed(
                tenant,
                group_key=serializer.validated_data["group_key"],
                item_ids=[str(value) for value in serializer.validated_data.get("item_ids", [])],
                actor=request.user,
                reason=serializer.validated_data.get("reason", ""),
            )
        except ValueError as exc:
            raise DRFValidationError({"group_key": str(exc)})
        record("website.sample_content_reviewed", tenant=tenant, actor=request.user, after=result, request=request)
        return Response(result, status=status.HTTP_200_OK)


class WebsiteBrandingDesignerPayloadSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    short_name = serializers.CharField(max_length=100, required=False, allow_blank=True)
    primary_email = serializers.EmailField(required=False, allow_blank=True)
    primary_phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    address = serializers.CharField(required=False, allow_blank=True)
    city = serializers.CharField(max_length=100, required=False, allow_blank=True)
    state = serializers.CharField(max_length=100, required=False, allow_blank=True)
    country = serializers.CharField(max_length=64, required=False, allow_blank=True)
    site_title = serializers.CharField(max_length=255, required=False, allow_blank=True)
    tagline = serializers.CharField(max_length=255, required=False, allow_blank=True)
    homepage_meta_title = serializers.CharField(max_length=255, required=False, allow_blank=True)
    homepage_meta_description = serializers.CharField(required=False, allow_blank=True)
    header_variant = serializers.CharField(max_length=64, required=False, allow_blank=True)
    footer_variant = serializers.CharField(max_length=64, required=False, allow_blank=True)
    enable_accessibility_toolbar = serializers.BooleanField(required=False)
    enable_dark_mode_toggle = serializers.BooleanField(required=False)
    enable_search = serializers.BooleanField(required=False)
    enable_language_switch = serializers.BooleanField(required=False)
    logo_file = serializers.UUIDField(required=False, allow_null=True)
    favicon_file = serializers.UUIDField(required=False, allow_null=True)
    primary_color = serializers.CharField(max_length=16, required=False, allow_blank=True)
    secondary_color = serializers.CharField(max_length=16, required=False, allow_blank=True)
    accent_color = serializers.CharField(max_length=16, required=False, allow_blank=True)
    font_family = serializers.CharField(max_length=100, required=False, allow_blank=True)
    homepage_layout_key = serializers.CharField(max_length=64, required=False, allow_blank=True)
    design_tokens = serializers.DictField(required=False)


class WebsiteBrandingDesignerView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view", "PATCH": "website.configure"}

    def get(self, request):
        return Response(branding_preview_payload(get_current_tenant(request), {}))

    def patch(self, request):
        serializer = WebsiteBrandingDesignerPayloadSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            result = apply_branding_payload(get_current_tenant(request), serializer.validated_data, actor=request.user)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages)
        return Response(result, status=status.HTTP_200_OK)


class WebsiteBrandingDesignerPreviewView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "website.preview"}

    def post(self, request):
        serializer = WebsiteBrandingDesignerPayloadSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return Response(branding_preview_payload(get_current_tenant(request), serializer.validated_data))


class WebsiteBrandingReadinessView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view"}

    def get(self, request):
        return Response(branding_readiness_payload(get_current_tenant(request), {}))


class WebsiteLaunchActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=[
        "open_public_site",
        "put_under_maintenance",
        "enable_indexing",
        "disable_indexing",
        "mark_tenant_active",
    ])
    force = serializers.BooleanField(default=False, required=False)
    maintenance_message = serializers.CharField(required=False, allow_blank=True)


class WebsiteLaunchCenterView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        return Response(website_launch_center_payload(get_current_tenant(request)))


class WebsiteLaunchActionView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "website.configure"}

    def post(self, request):
        serializer = WebsiteLaunchActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tenant = get_current_tenant(request)
        before = website_launch_center_payload(tenant).get("public_status", {})
        try:
            result = apply_launch_action(tenant, serializer.validated_data, actor=request.user)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages)
        record(
            f"website.launch_action.{serializer.validated_data['action']}",
            tenant=tenant,
            actor=request.user,
            before=before,
            after={"action": serializer.validated_data, "public_status": result.get("public_status", {}), "summary": result.get("summary", {})},
            request=request,
        )
        return Response(result, status=status.HTTP_200_OK)


class WebsitePublicOperationsView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        return Response(public_operations_readiness(get_current_tenant(request)))

class WebsiteSetupWizardSerializer(serializers.Serializer):
    wizard_preset_key = serializers.SlugField(max_length=96, required=False, allow_blank=True)
    design_preset_key = serializers.SlugField(max_length=96, required=False, allow_blank=True)
    institution_type = serializers.CharField(max_length=64, required=False, allow_blank=True)
    site_title = serializers.CharField(max_length=255, required=False, allow_blank=True)
    tagline = serializers.CharField(max_length=255, required=False, allow_blank=True)
    default_language = serializers.CharField(max_length=16, required=False, allow_blank=True)
    enabled_languages = serializers.ListField(child=serializers.CharField(max_length=16), required=False, allow_empty=True)
    primary_email = serializers.EmailField(required=False, allow_blank=True)
    primary_phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    address = serializers.CharField(required=False, allow_blank=True)
    city = serializers.CharField(max_length=100, required=False, allow_blank=True)
    state = serializers.CharField(max_length=100, required=False, allow_blank=True)
    homepage_meta_title = serializers.CharField(max_length=255, required=False, allow_blank=True)
    homepage_meta_description = serializers.CharField(required=False, allow_blank=True)
    feature_keys = serializers.ListField(child=serializers.SlugField(max_length=96), required=False, allow_empty=True)
    homepage_section_keys = serializers.ListField(child=serializers.SlugField(max_length=96), required=False, allow_empty=True)
    apply_design_preset = serializers.BooleanField(default=True, required=False)
    create_navigation = serializers.BooleanField(default=True, required=False)
    create_homepage_sections = serializers.BooleanField(default=True, required=False)
    deactivate_unselected_homepage_sections = serializers.BooleanField(default=False, required=False)
    publish_pages = serializers.BooleanField(default=False, required=False)
    force_update_existing = serializers.BooleanField(default=False, required=False)
    enable_language_switch = serializers.BooleanField(default=True, required=False)
    enable_search = serializers.BooleanField(default=True, required=False)
    enable_accessibility_toolbar = serializers.BooleanField(default=True, required=False)
    enable_notice_ticker = serializers.BooleanField(default=True, required=False)
    enable_breadcrumbs = serializers.BooleanField(default=True, required=False)
    starter_mode = serializers.ChoiceField(choices=["blank", "sample"], default="blank", required=False)
    demo_blueprint_key = serializers.SlugField(max_length=128, required=False, allow_blank=True)
    mark_active = serializers.BooleanField(default=True, required=False)


class WebsiteSetupWizardCatalogView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view"}

    def get(self, request):
        return Response(setup_wizard_catalog_payload(get_current_tenant(request)))


class WebsiteSetupWizardPreviewView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "website.preview"}

    def post(self, request):
        serializer = WebsiteSetupWizardSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(setup_wizard_plan(get_current_tenant(request), serializer.validated_data, dry_run=True))


class WebsiteSetupWizardApplyView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "website.configure"}

    def post(self, request):
        serializer = WebsiteSetupWizardSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tenant = get_current_tenant(request)
        result = apply_setup_wizard(tenant, serializer.validated_data, actor=request.user, dry_run=False)
        result_payload = result.as_dict()
        if not (any("invalid" in warning.lower() or "not available" in warning.lower() for warning in result.warnings) and not result.feature_result):
            record("website.setup_wizard_applied", tenant=tenant, actor=request.user, after={"input": serializer.validated_data, "result": result_payload}, request=request)
        response_status = status.HTTP_400_BAD_REQUEST if any("invalid" in warning.lower() or "not available" in warning.lower() for warning in result.warnings) and not result.feature_result else status.HTTP_200_OK
        return Response(result_payload, status=response_status)


class WebsiteFeatureGenerateSerializer(serializers.Serializer):
    feature_keys = serializers.ListField(child=serializers.SlugField(max_length=96), allow_empty=False)
    publish_pages = serializers.BooleanField(default=False)
    create_navigation = serializers.BooleanField(default=True)
    create_homepage_sections = serializers.BooleanField(default=True)
    force_update_existing = serializers.BooleanField(default=False)
    dry_run = serializers.BooleanField(default=False)


class WebsiteAcademicFeatureCatalogView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view"}

    def get(self, request):
        return Response(academic_feature_catalog_payload(get_current_tenant(request)))


class WebsiteAcademicFeaturePreviewView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "website.preview"}

    def post(self, request):
        serializer = WebsiteFeatureGenerateSerializer(data={**request.data, "dry_run": True})
        serializer.is_valid(raise_exception=True)
        return Response(feature_selection_preview(get_current_tenant(request), serializer.validated_data["feature_keys"]))


class WebsiteAcademicFeatureGenerateView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "website.configure"}

    def post(self, request):
        serializer = WebsiteFeatureGenerateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tenant = get_current_tenant(request)
        result = generate_academic_website_features(
            tenant,
            serializer.validated_data["feature_keys"],
            actor=request.user,
            publish_pages=serializer.validated_data["publish_pages"],
            create_navigation=serializer.validated_data["create_navigation"],
            create_homepage_sections=serializer.validated_data["create_homepage_sections"],
            force_update_existing=serializer.validated_data["force_update_existing"],
            dry_run=serializer.validated_data["dry_run"],
        )
        payload = result.as_dict()
        if not serializer.validated_data["dry_run"]:
            record("website.features_generated", tenant=tenant, actor=request.user, after={"input": serializer.validated_data, "result": payload}, request=request)
        return Response(payload, status=status.HTTP_200_OK)

class WebsiteOverviewView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view"}

    def get(self, request):
        # This dashboard endpoint is read-only. System catalog/preset seeding
        # must happen through seed commands or explicit write flows, not on
        # every GET request, because local SQLite can lock under concurrent
        # dashboard API requests.
        tenant = get_current_tenant(request)
        return Response(website_overview(tenant))


class WebsiteConfigView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view", "PATCH": "website.configure"}

    def get(self, request):
        config = ensure_website_config(get_current_tenant(request))
        return Response(WebsiteConfigSerializer(config, context={"request": request}).data)

    def patch(self, request):
        tenant = get_current_tenant(request)
        config = ensure_website_config(tenant)
        before = _website_config_snapshot(config)
        serializer = WebsiteConfigSerializer(config, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        record("website.config_updated", tenant=tenant, actor=request.user, obj=config, before=before, after=_website_config_snapshot(config), request=request)
        return Response(serializer.data)


class WebsiteTemplatePresetListView(generics.ListAPIView):
    serializer_class = WebsiteTemplatePresetSerializer
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view"}

    def get_queryset(self):
        # Read-only list; do not mutate preset rows during dashboard reads.
        return WebsiteTemplatePreset.objects.filter(is_active=True).order_by("institution_type", "name")


class WebsiteTemplatePresetApplyView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "website.configure"}

    def post(self, request):
        serializer = WebsiteTemplatePresetApplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        preset_key = serializer.validated_data["preset_key"]
        ensure_system_presets()
        get_object_or_404(WebsiteTemplatePreset, key=preset_key, is_active=True)
        tenant = get_current_tenant(request)
        result = apply_preset_to_tenant(
            tenant,
            preset_key,
            force_update_existing=serializer.validated_data.get("force_update_existing", False),
        )
        record("website.preset_applied", tenant=tenant, actor=request.user, after={"preset_key": preset_key, **result.as_dict()}, request=request)
        return Response(result.as_dict(), status=status.HTTP_200_OK)




class WebsiteTemplatePresetPreviewView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.preview"}

    def get(self, request, key):
        tenant = get_current_tenant(request)
        return Response(preset_preview_payload(tenant, key))


class WebsiteLinkBuilderCatalogView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.navigation.manage"}

    def get(self, request):
        return Response(link_builder_catalog_payload(get_current_tenant(request)))


class WebsiteNavigationListCreateView(WebsiteAuditMixin, TenantListCreateView):
    audit_action_prefix = "website.navigation"
    model = PublicNavigationItem
    serializer_class = PublicNavigationItemSerializer
    required_permission = {"GET": "website.navigation.manage", "POST": "website.navigation.manage"}
    ordering = "sequence"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        qs = (
            PublicNavigationItem.objects.for_tenant(tenant)
            .select_related("parent", "page", "document")
            .annotate(child_count=Count("children"))
            .order_by("menu_area", "sequence", "label")
        )
        menu_area = self.request.query_params.get("menu_area")
        parent = self.request.query_params.get("parent")
        if menu_area:
            qs = qs.filter(menu_area=menu_area)
        if parent == "root":
            qs = qs.filter(parent__isnull=True)
        elif parent:
            qs = qs.filter(parent_id=parent)
        return qs


class WebsiteNavigationDetailView(WebsiteAuditMixin, TenantDetailView):
    audit_action_prefix = "website.navigation"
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


class WebsiteNavigationTreeView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.navigation.manage"}

    def get(self, request):
        tenant = get_current_tenant(request)
        menu_area = request.query_params.get("menu_area")
        include_inactive = request.query_params.get("include_inactive") == "1"
        if menu_area:
            return Response({menu_area: build_navigation_tree(tenant, menu_area=menu_area, include_inactive=include_inactive)})
        return Response(
            {
                area: build_navigation_tree(tenant, menu_area=area, include_inactive=include_inactive)
                for area in [
                    PublicNavigationItem.MenuArea.TOPBAR,
                    PublicNavigationItem.MenuArea.MAIN,
                    PublicNavigationItem.MenuArea.FOOTER,
                    PublicNavigationItem.MenuArea.SIDEBAR,
                    PublicNavigationItem.MenuArea.MOBILE_QUICK,
                ]
            }
        )


class WebsiteNavigationReorderView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "website.navigation.manage"}

    @transaction.atomic
    def post(self, request):
        tenant = get_current_tenant(request)
        serializer = NavigationReorderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = 0
        before = []
        after = []
        for row in serializer.validated_data["items"]:
            item = get_object_or_404(PublicNavigationItem.objects.for_tenant(tenant), id=row["id"])
            before.append(audit_snapshot(item))
            if "parent" in row:
                parent_id = row["parent"]
                if parent_id is None:
                    item.parent = None
                else:
                    item.parent = get_object_or_404(PublicNavigationItem.objects.for_tenant(tenant), id=parent_id)
            if "menu_area" in row:
                item.menu_area = row["menu_area"]
            item.sequence = row["sequence"]
            item.full_clean()
            item.save(update_fields=["parent", "menu_area", "sequence", "updated_at"])
            after.append(audit_snapshot(item))
            updated += 1
        record("website.navigation_reordered", tenant=tenant, actor=request.user, before={"items": before}, after={"items": after, "updated": updated}, request=request)
        return Response({"updated": updated})


class WebsiteRenderPreviewView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.preview"}

    def get(self, request):
        include_inactive = request.query_params.get("include_inactive", "1") != "0"
        return Response(builder_preview_payload(get_current_tenant(request), include_inactive=include_inactive))


class WebsiteHomepagePreviewView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.preview"}

    def get(self, request):
        include_inactive = request.query_params.get("include_inactive", "1") != "0"
        return Response(homepage_visual_preview_payload(get_current_tenant(request), include_inactive=include_inactive))


class WebsiteHomepageReadinessView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        include_inactive = request.query_params.get("include_inactive", "0") == "1"
        return Response(homepage_readiness_report(get_current_tenant(request), include_inactive=include_inactive))


class WebsiteLocalizationSummaryView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view"}

    def get(self, request):
        return Response(website_localization_summary(get_current_tenant(request)))


class WebsiteAccessibilityAuditView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        return Response(website_accessibility_audit(get_current_tenant(request)))


class WebsiteBrokenLinksView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        return Response(broken_link_report(get_current_tenant(request)))



class WebsiteOnboardingChecklistView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view"}

    def get(self, request):
        return Response(website_onboarding_checklist(get_current_tenant(request)))


class WebsitePhase1HandoffSummaryView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        return Response(website_phase1_handoff_summary(get_current_tenant(request)))


class WebsitePublishReadinessView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        return Response(website_publish_readiness(get_current_tenant(request)))


class WebsiteCompliancePagesView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        return Response(compliance_page_matrix(get_current_tenant(request)))


class WebsiteMediaAssetListView(generics.ListAPIView):
    serializer_class = WebsiteMediaAssetSerializer
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private"}

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        qs = filter_file_assets_for_subadmin(self.request.user, tenant, FileAsset.objects.filter(tenant=tenant).order_by("-created_at"))
        visibility = self.request.query_params.get("visibility")
        media_type = self.request.query_params.get("media_type")
        q = (self.request.query_params.get("q") or "").strip()
        if visibility:
            qs = qs.filter(visibility=visibility)
        if media_type == "image":
            qs = qs.filter(mime_type__startswith="image/")
        elif media_type == "document":
            qs = qs.exclude(mime_type__startswith="image/")
        if q:
            qs = qs.filter(original_filename__icontains=q)
        return qs


class ReusableContentBlockListCreateView(WebsiteAuditMixin, TenantListCreateView):
    audit_action_prefix = "website.reusable_block"
    model = ReusableContentBlock
    serializer_class = ReusableContentBlockSerializer
    required_permission = {"GET": "website.view", "POST": "website.blocks.manage"}
    ordering = "block_type"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        qs = ReusableContentBlock.objects.for_tenant(tenant).prefetch_related("linked_assets").order_by("block_type", "title")
        block_type = self.request.query_params.get("block_type")
        status_value = self.request.query_params.get("status")
        if block_type:
            qs = qs.filter(block_type=block_type)
        if status_value:
            qs = qs.filter(status=status_value)
        return qs


class ReusableContentBlockDetailView(WebsiteAuditMixin, TenantDetailView):
    audit_action_prefix = "website.reusable_block"
    model = ReusableContentBlock
    serializer_class = ReusableContentBlockSerializer
    required_permission = {
        "GET": "website.view",
        "PATCH": "website.blocks.manage",
        "PUT": "website.blocks.manage",
        "DELETE": "website.blocks.manage",
    }

    def get_queryset(self):
        return ReusableContentBlock.objects.for_tenant(get_current_tenant(self.request)).prefetch_related("linked_assets").order_by("block_type", "title")

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.status = ReusableContentBlock.BlockStatus.ARCHIVED
        instance.save(update_fields=["is_active", "status", "updated_at"])


class ReusableContentBlockPreviewView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.preview"}

    def get(self, request, pk):
        block = get_object_or_404(
            ReusableContentBlock.objects.for_tenant(get_current_tenant(request)).prefetch_related("linked_assets"),
            pk=pk,
        )
        return Response(reusable_content_block_payload(block))


class WebsiteStructuredPageListCreateView(TenantListCreateView):
    model = PublicPage
    serializer_class = WebsiteStructuredPageSerializer
    required_permission = {"GET": "website.view", "POST": "website.pages.create"}
    publish_permission = "website.pages.publish"
    ordering = "title"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        qs = filter_pages_for_subadmin(self.request.user, tenant, PublicPage.objects.for_tenant(tenant)).order_by("title", "slug")
        page_type = self.request.query_params.get("page_type")
        status_value = self.request.query_params.get("status")
        if page_type:
            qs = qs.filter(page_type_key=page_type)
        if status_value:
            qs = qs.filter(status=status_value)
        return qs

    def perform_create(self, serializer):
        self._check_publish(serializer)
        extra = {"tenant": get_current_tenant(self.request), "created_by": self.request.user}
        if serializer.validated_data.get("status") == PublicContentStatus.PUBLISHED:
            extra["published_at"] = timezone.now()
        page = serializer.save(**extra)
        record("website.page.created", tenant=get_current_tenant(self.request), actor=self.request.user, obj=page, after=audit_snapshot(page), request=self.request)
        if page.status == PublicContentStatus.PUBLISHED:
            from apps.search.services import index_public_page

            index_public_page(page)


class WebsiteStructuredPageDetailView(TenantDetailView):
    model = PublicPage
    serializer_class = WebsiteStructuredPageSerializer
    required_permission = {
        "GET": "website.view",
        "PATCH": "website.pages.edit",
        "PUT": "website.pages.edit",
        "DELETE": "website.pages.archive",
    }
    publish_permission = "website.pages.publish"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return filter_pages_for_subadmin(self.request.user, tenant, PublicPage.objects.for_tenant(tenant)).order_by("title", "slug")

    def perform_update(self, serializer):
        self._check_publish(serializer)
        before_page = PublicPage.objects.get(pk=serializer.instance.pk)
        before = audit_snapshot(before_page)
        extra = {"updated_by": self.request.user}
        if serializer.validated_data.get("status") == PublicContentStatus.PUBLISHED:
            extra["published_at"] = timezone.now()
        page = serializer.save(**extra)
        mark_public_page_sample_reviewed(page, self.request.user, reason="Sample page edited in website page builder.")
        record("website.page.updated", tenant=get_current_tenant(self.request), actor=self.request.user, obj=page, before=before, after=audit_snapshot(page), request=self.request)
        if page.status == PublicContentStatus.PUBLISHED:
            from apps.search.services import index_public_page

            index_public_page(page)

    def perform_destroy(self, instance):
        before = audit_snapshot(instance)
        instance.status = PublicContentStatus.ARCHIVED
        instance.updated_by = self.request.user
        instance.save(update_fields=["status", "updated_by", "updated_at"])
        record("website.page.archived", tenant=get_current_tenant(self.request), actor=self.request.user, obj=instance, before=before, after=audit_snapshot(instance), request=self.request)


class WebsiteStructuredPagePreviewView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.preview"}

    def get(self, request, pk):
        tenant = get_current_tenant(request)
        page = get_object_or_404(filter_pages_for_subadmin(request.user, tenant, PublicPage.objects.for_tenant(tenant)), pk=pk)
        payload = structured_page_preview_payload(tenant, page)
        payload["publish_check"] = page_publish_check_payload(tenant, page)
        payload["preview_mode"] = {
            "is_dashboard_preview": True,
            "can_show_unpublished": True,
            "note": "This is a dashboard preview. The public URL only works for visitors after publishing.",
        }
        return Response(payload)


class WebsiteStructuredPagePublishCheckView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.preview"}

    def get(self, request, pk):
        tenant = get_current_tenant(request)
        page = get_object_or_404(filter_pages_for_subadmin(request.user, tenant, PublicPage.objects.for_tenant(tenant)), pk=pk)
        return Response(page_publish_check_payload(tenant, page))


class WebsiteStructuredPagePublishView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "website.pages.publish"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        page = get_object_or_404(filter_pages_for_subadmin(request.user, tenant, PublicPage.objects.for_tenant(tenant)), pk=pk)
        change_summary = str(request.data.get("change_summary") or "").strip()
        try:
            before = audit_snapshot(page)
            result = publish_page_after_checks(tenant, page, user=request.user, change_summary=change_summary)
            record("website.page.published", tenant=tenant, actor=request.user, obj=page, before=before, after={"page": result.get("page"), "version": result.get("version")}, request=request)
            return Response(result, status=status.HTTP_200_OK)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages)


class WebsiteStructuredPageWorkflowView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {
        "POST": "website.pages.edit",
    }

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        page = get_object_or_404(filter_pages_for_subadmin(request.user, tenant, PublicPage.objects.for_tenant(tenant)), pk=pk)
        serializer = ContentWorkflowActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        action = serializer.validated_data["action"]
        permission_by_action = {
            "submit_for_review": "website.pages.edit",
            "approve": "website.pages.review",
            "request_changes": "website.pages.review",
            "publish_approved": "website.pages.publish",
            "archive": "website.pages.archive",
        }
        required = permission_by_action.get(action)
        if required:
            from apps.rbac.permissions import user_has_permission

            if not user_has_permission(request.user, tenant, required):
                return Response({"detail": "You do not have permission for this workflow action."}, status=status.HTTP_403_FORBIDDEN)
        try:
            before = audit_snapshot(page)
            result = run_page_workflow_action(
                tenant,
                page,
                action=action,
                user=request.user,
                change_summary=serializer.validated_data.get("change_summary", ""),
            )
            record(f"website.page_workflow.{action}", tenant=tenant, actor=request.user, obj=page, before=before, after=result, request=request)
            return Response(result, status=status.HTTP_200_OK)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages)


class WebsiteReviewQueueView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.pages.review"}

    def get(self, request):
        serializer = WebsiteReviewQueueSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        tenant = get_current_tenant(request)
        payload = website_review_queue(
            tenant,
            status_filter=serializer.validated_data.get("status"),
        )
        allowed_page_ids = {str(value) for value in _visible_public_page_ids_for_user(request.user, tenant)}
        payload["items"] = [item for item in payload.get("items", []) if str(item.get("page", {}).get("id") or item.get("object_id") or "") in allowed_page_ids]
        payload["summary"] = {
            "total": len(payload["items"]),
            "under_review": sum(1 for item in payload["items"] if item.get("status") == PublicContentStatus.UNDER_REVIEW),
            "changes_requested": sum(1 for item in payload["items"] if item.get("status") == PublicContentStatus.CHANGES_REQUESTED),
            "approved": sum(1 for item in payload["items"] if item.get("status") == PublicContentStatus.APPROVED),
        }
        payload["runtime_scope"] = subadmin_runtime_scope_payload(request.user, tenant)
        return Response(payload)


class WebsiteStructuredPageValidateView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "website.pages.edit"}

    def post(self, request):
        serializer = StructuredPageValidateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return Response(
            validate_structured_page_fields(
                data.get("page_type_key"),
                data.get("structured_content") or {},
                content_body=data.get("content_body") or "",
                tenant=get_current_tenant(request),
                require_public_media=request.data.get("status") == PublicContentStatus.PUBLISHED,
            )
        )


class HomepageSectionEditorCatalogView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.homepage.manage"}

    def get(self, request):
        return Response(homepage_section_editor_catalog(), status=status.HTTP_200_OK)


class HomepageSectionListCreateView(WebsiteAuditMixin, TenantListCreateView):
    audit_action_prefix = "website.homepage_section"
    model = HomepageSection
    serializer_class = HomepageSectionSerializer
    required_permission = {"GET": "website.homepage.manage", "POST": "website.homepage.manage"}
    ordering = "sequence"


class HomepageSectionDetailView(WebsiteAuditMixin, TenantDetailView):
    audit_action_prefix = "website.homepage_section"
    model = HomepageSection
    serializer_class = HomepageSectionSerializer
    required_permission = {
        "GET": "website.homepage.manage",
        "PATCH": "website.homepage.manage",
        "PUT": "website.homepage.manage",
        "DELETE": "website.homepage.manage",
    }

    def perform_update(self, serializer):
        super().perform_update(serializer)
        mark_homepage_section_sample_reviewed(
            serializer.instance,
            self.request.user,
            reason="Sample homepage section edited in homepage builder.",
        )


class HomepageSectionReorderView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "website.homepage.manage"}

    @transaction.atomic
    def post(self, request):
        tenant = get_current_tenant(request)
        serializer = HomepageSectionReorderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = []
        before = []
        for row in serializer.validated_data["items"]:
            section = get_object_or_404(HomepageSection.objects.for_tenant(tenant), id=row["id"])
            before.append(audit_snapshot(section))
            section.sequence = row["sequence"]
            update_fields = ["sequence", "updated_at"]
            if "is_active" in row:
                section.is_active = row["is_active"]
                update_fields.append("is_active")
            section.full_clean()
            section.save(update_fields=update_fields)
            updated.append({"id": str(section.id), "sequence": section.sequence, "is_active": section.is_active})
        record("website.homepage_sections_reordered", tenant=tenant, actor=request.user, before={"items": before}, after={"items": updated}, request=request)
        return Response({"updated": len(updated), "items": updated}, status=status.HTTP_200_OK)


class FooterColumnListCreateView(WebsiteAuditMixin, TenantListCreateView):
    audit_action_prefix = "website.footer_column"
    model = FooterColumn
    serializer_class = FooterColumnSerializer
    required_permission = {"GET": "website.footer.manage", "POST": "website.footer.manage"}
    ordering = "sequence"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return FooterColumn.objects.for_tenant(tenant).annotate(link_count=Count("links")).order_by("sequence", "title")


class FooterColumnDetailView(WebsiteAuditMixin, TenantDetailView):
    audit_action_prefix = "website.footer_column"
    model = FooterColumn
    serializer_class = FooterColumnSerializer
    required_permission = {
        "GET": "website.footer.manage",
        "PATCH": "website.footer.manage",
        "PUT": "website.footer.manage",
        "DELETE": "website.footer.manage",
    }

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return FooterColumn.objects.for_tenant(tenant).annotate(link_count=Count("links")).order_by("sequence", "title")


class FooterLinkListCreateView(WebsiteAuditMixin, TenantListCreateView):
    audit_action_prefix = "website.footer_link"
    model = FooterLink
    serializer_class = FooterLinkSerializer
    required_permission = {"GET": "website.footer.manage", "POST": "website.footer.manage"}
    ordering = "sequence"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        qs = FooterLink.objects.for_tenant(tenant).select_related("column", "page", "document").order_by("column__sequence", "sequence", "label")
        column_id = self.request.query_params.get("column")
        if column_id:
            qs = qs.filter(column_id=column_id)
        return qs


class FooterLinkDetailView(WebsiteAuditMixin, TenantDetailView):
    audit_action_prefix = "website.footer_link"
    model = FooterLink
    serializer_class = FooterLinkSerializer
    required_permission = {
        "GET": "website.footer.manage",
        "PATCH": "website.footer.manage",
        "PUT": "website.footer.manage",
        "DELETE": "website.footer.manage",
    }

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return FooterLink.objects.for_tenant(tenant).select_related("column", "page", "document").order_by("column__sequence", "sequence", "label")


class PublicLinkGroupListCreateView(WebsiteAuditMixin, TenantListCreateView):
    audit_action_prefix = "website.quick_link_group"
    model = PublicLinkGroup
    serializer_class = PublicLinkGroupSerializer
    required_permission = {"GET": "website.navigation.manage", "POST": "website.navigation.manage"}
    ordering = "sequence"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return PublicLinkGroup.objects.for_tenant(tenant).annotate(link_count=Count("links")).prefetch_related("links").order_by("area", "sequence", "name")


class PublicLinkGroupDetailView(WebsiteAuditMixin, TenantDetailView):
    audit_action_prefix = "website.quick_link_group"
    model = PublicLinkGroup
    serializer_class = PublicLinkGroupSerializer
    required_permission = {
        "GET": "website.navigation.manage",
        "PATCH": "website.navigation.manage",
        "PUT": "website.navigation.manage",
        "DELETE": "website.navigation.manage",
    }

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return PublicLinkGroup.objects.for_tenant(tenant).annotate(link_count=Count("links")).prefetch_related("links").order_by("area", "sequence", "name")


class PublicQuickLinkListCreateView(WebsiteAuditMixin, TenantListCreateView):
    audit_action_prefix = "website.quick_link"
    model = PublicQuickLink
    serializer_class = PublicQuickLinkSerializer
    required_permission = {"GET": "website.navigation.manage", "POST": "website.navigation.manage"}
    ordering = "sequence"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        qs = PublicQuickLink.objects.for_tenant(tenant).select_related("group").order_by("group__area", "group__sequence", "sequence", "label")
        group_id = self.request.query_params.get("group")
        area = self.request.query_params.get("area")
        if group_id:
            qs = qs.filter(group_id=group_id)
        if area:
            qs = qs.filter(group__area=area)
        return qs


class PublicQuickLinkDetailView(WebsiteAuditMixin, TenantDetailView):
    audit_action_prefix = "website.quick_link"
    model = PublicQuickLink
    serializer_class = PublicQuickLinkSerializer
    required_permission = {
        "GET": "website.navigation.manage",
        "PATCH": "website.navigation.manage",
        "PUT": "website.navigation.manage",
        "DELETE": "website.navigation.manage",
    }

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return PublicQuickLink.objects.for_tenant(tenant).select_related("group").order_by("group__area", "group__sequence", "sequence", "label")


class PageTypeCatalogListView(generics.ListAPIView):
    serializer_class = PageTypeCatalogSerializer
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view"}

    def get_queryset(self):
        # Read-only catalog endpoint; seeding belongs to setup/seed commands.
        return PageTypeCatalog.objects.filter(is_active=True).prefetch_related("fields").order_by("name")


class PageTemplateFieldListView(generics.ListAPIView):
    serializer_class = PublicPageTemplateFieldSerializer
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view"}

    def get_queryset(self):
        # Read-only catalog endpoint; seeding belongs to setup/seed commands.
        qs = PublicPageTemplateField.objects.select_related("page_type").filter(is_active=True).order_by("page_type__name", "sequence")
        page_type = self.request.query_params.get("page_type")
        if page_type:
            qs = qs.filter(page_type__key=page_type)
        return qs


class ContentVersionListView(generics.ListAPIView):
    serializer_class = ContentVersionSerializer
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view"}

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        qs = ContentVersion.objects.for_tenant(tenant).select_related("created_by", "published_by").order_by("-created_at")
        qs = _scope_page_related_queryset_for_user(qs, self.request.user, tenant)
        content_type = self.request.query_params.get("content_type")
        object_id = self.request.query_params.get("object_id")
        if content_type:
            qs = qs.filter(content_type=content_type)
        if object_id:
            qs = qs.filter(object_id=object_id)
        return qs


class ContentTranslationListCreateView(WebsiteAuditMixin, TenantListCreateView):
    audit_action_prefix = "website.translation"
    model = ContentTranslation
    serializer_class = ContentTranslationSerializer
    required_permission = {"GET": "website.view", "POST": "website.pages.edit"}
    ordering = "-created_at"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        qs = ContentTranslation.objects.for_tenant(tenant).select_related("created_by", "reviewed_by", "published_by").order_by("content_type", "language_code", "-version_number")
        qs = _scope_page_related_queryset_for_user(qs, self.request.user, tenant)
        content_type = self.request.query_params.get("content_type")
        object_id = self.request.query_params.get("object_id")
        language_code = self.request.query_params.get("language_code")
        if content_type:
            qs = qs.filter(content_type=content_type)
        if object_id:
            qs = qs.filter(object_id=object_id)
        if language_code:
            qs = qs.filter(language_code=language_code)
        return qs

    def perform_create(self, serializer):
        tenant = get_current_tenant(self.request)
        if serializer.validated_data.get("content_type") == WEBSITE_PAGE_CONTENT_TYPE:
            _assert_public_page_visible_for_user(self.request.user, tenant, serializer.validated_data.get("object_id"))
        translation = serializer.save(tenant=tenant, created_by=self.request.user)
        record("website.translation.created", tenant=tenant, actor=self.request.user, obj=translation, after=audit_snapshot(translation), request=self.request)


class ContentTranslationDetailView(WebsiteAuditMixin, TenantDetailView):
    audit_action_prefix = "website.translation"
    model = ContentTranslation
    serializer_class = ContentTranslationSerializer
    required_permission = {
        "GET": "website.view",
        "PATCH": "website.pages.edit",
        "PUT": "website.pages.edit",
        "DELETE": "website.pages.edit",
    }

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        qs = ContentTranslation.objects.for_tenant(tenant).select_related("created_by", "reviewed_by", "published_by")
        return _scope_page_related_queryset_for_user(qs, self.request.user, tenant)

    def perform_update(self, serializer):
        tenant = get_current_tenant(self.request)
        content_type = serializer.validated_data.get("content_type", serializer.instance.content_type)
        object_id = serializer.validated_data.get("object_id", serializer.instance.object_id)
        if content_type == WEBSITE_PAGE_CONTENT_TYPE:
            _assert_public_page_visible_for_user(self.request.user, tenant, object_id)
        super().perform_update(serializer)


class ContentTranslationPublishView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "website.pages.review"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        translation = get_object_or_404(
            _scope_page_related_queryset_for_user(ContentTranslation.objects.for_tenant(tenant), request.user, tenant),
            pk=pk,
        )
        before = audit_snapshot(translation)
        translation.status = ContentTranslation._meta.get_field("status").choices[-3][0] if False else "published"
        translation.published_by = request.user if getattr(request.user, "is_authenticated", False) else None
        translation.published_at = timezone.now()
        translation.save(update_fields=["status", "published_by", "published_at", "updated_at"])
        record("website.translation.published", tenant=tenant, actor=request.user, obj=translation, before=before, after=audit_snapshot(translation), request=request)
        return Response(ContentTranslationSerializer(translation, context={"request": request}).data, status=status.HTTP_200_OK)


class WebsiteHealthView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        return Response(website_health(get_current_tenant(request)))


class WebsitePresetDetailView(generics.RetrieveAPIView):
    serializer_class = WebsiteTemplatePresetSerializer
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view"}
    lookup_field = "key"

    def get_queryset(self):
        # Read-only detail endpoint; do not mutate presets during GET.
        return WebsiteTemplatePreset.objects.filter(is_active=True)
