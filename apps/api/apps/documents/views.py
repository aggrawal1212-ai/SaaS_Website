from django.conf import settings
from django.db.models import Count, F, Q
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from django.utils import timezone
from django.http import HttpResponse, HttpResponseRedirect
from rest_framework.views import APIView

from apps.audit.services import record
from apps.rbac.permissions import HasTenantPermission, user_has_permission
from apps.core.views import TenantDetailView, TenantListCreateView
from apps.tenants.middleware import get_current_tenant
from apps.tenants.models import Tenant
from apps.public_site.public_access import get_public_tenant_or_raise
from apps.website_config.sample_guidance import mark_file_asset_sample_reviewed
from apps.accounts.subadmin_access import assert_file_asset_in_subadmin_scope, filter_file_assets_for_subadmin
from apps.public_site.cache import public_cache_response
from apps.public_site.public_urls import tenant_public_url
from apps.observability.models import PublicAnalyticsEvent
from apps.observability.services import record_public_analytics_event

from .models import CDNInvalidationRequest, DirectUploadProviderEventLog, DocumentCategory, DirectUploadSession, DocumentLifecycleEvent, FileAsset, MediaAuditReportDelivery, MediaBillingEvent, MediaJob, RestrictedDocumentAccessGrant, TenantMediaQuota
from .derivatives import cleanup_asset_derivatives, generate_asset_derivatives, queue_asset_derivatives
from .usage import asset_usage_payload
from .serializers import CDNInvalidationRequestSerializer, DirectUploadProviderEventLogSerializer, DirectUploadSessionSerializer, DocumentCategorySerializer, DocumentLifecycleEventSerializer, FileAssetSerializer, FileAssetUpdateSerializer, MediaAuditReportDeliverySerializer, MediaBillingEventSerializer, MediaJobSerializer, PublicFileAssetSerializer, RestrictedDocumentAccessGrantSerializer, TenantMediaQuotaSerializer
from .services import apply_archive_retention, change_asset_visibility, create_lifecycle_event, delete_asset_file, file_checksum, purge_archived_asset_files, replace_asset_file, save_upload_for_asset
from .lifecycle import asset_snapshot, normalize_public_asset_metadata, refresh_asset_lifecycle_status, validate_upload_guardrails
from .image_processing import finalize_asset_image_metadata
from .storage_urls import asset_access_url_payload
from .storage_health import media_storage_health_payload
from .maintenance import media_maintenance_payload, run_media_maintenance_action
from .analytics import media_analytics_csv_response, media_analytics_payload, media_audit_report_csv_response, media_audit_report_payload
from .access_reviews import has_active_restricted_access_grant, request_restricted_access, restricted_access_queryset, restricted_access_summary, review_restricted_access
from .cdn import cdn_invalidation_policy_payload, cdn_invalidation_queryset, process_cdn_invalidation_requests, queue_cdn_invalidation_for_asset
from .quotas import check_upload_quota, tenant_media_quota_payload
from .jobs import enqueue_media_job, media_job_summary, media_jobs_queryset, retry_media_job, run_media_job
from .direct_uploads import complete_direct_upload_session, direct_upload_sessions_queryset, prepare_direct_upload_session, record_direct_upload_scan_callback, verify_direct_upload_object
from .direct_upload_events import direct_upload_event_policy_payload
from .billing import billing_policy_payload, create_storage_snapshot_events, emit_media_billing_events, media_billing_csv_response, media_billing_queryset, record_media_billing_event
from .metadata_io import export_document_metadata_csv_response, import_document_metadata_csv, metadata_template_csv_response
from .provider_setup import media_provider_setup_checklist
from .review_reminders import send_document_review_reminders
from .storage_lifecycle import apply_storage_lifecycle_policy, storage_lifecycle_policy_payload
from .webhook_signatures import direct_upload_provider_signature_policy_payload, validate_direct_upload_provider_webhook_signature
from .provider_event_logs import process_and_log_provider_event, provider_event_logs_policy_payload, provider_event_logs_queryset, replay_provider_event_log
from .audit_delivery import deliver_media_audit_report, media_audit_delivery_list_payload, media_audit_delivery_policy_payload, media_governance_sla_csv_response, media_governance_sla_payload
from .closeout import p7_closeout_csv_response, p7_closeout_payload
from .media_manager import (
    ASSET_PURPOSE_BY_KEY,
    asset_type_from_upload,
    category_for_asset_type,
    category_payload,
    ensure_recommended_categories,
    get_media_manager_catalog,
    media_metadata_payload,
    summarize_media_assets,
    validate_asset_mime,
)


class DocumentManagerOptionsView(APIView):
    """Return document categories and owner choices for governance controls."""

    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private"}

    def get(self, request):
        tenant = get_current_tenant(request)
        from apps.accounts.models import TenantUserMembership

        memberships = (
            TenantUserMembership.objects.filter(
                tenant=tenant,
                status=TenantUserMembership.Status.ACTIVE,
            )
            .select_related("user")
            .prefetch_related("membership_roles__role")
            .order_by("user__full_name", "user__email")
        )
        owner_options = [
            {
                "id": str(row.user_id),
                "membership_id": str(row.id),
                "email": row.user.email,
                "name": row.user.full_name or row.user.email,
                "designation": row.designation,
                "roles": [mr.role.code for mr in row.membership_roles.all()],
            }
            for row in memberships
        ]
        categories = DocumentCategory.objects.filter(tenant=tenant).annotate(asset_count=Count("assets")).order_by("sequence", "name")
        return Response({
            "tenant": tenant.slug,
            "categories": DocumentCategorySerializer(categories, many=True, context={"request": request}).data,
            "owner_options": owner_options,
            "lifecycle_status_options": [
                {"key": key, "label": label}
                for key, label in FileAsset.LifecycleStatus.choices
                if key != FileAsset.LifecycleStatus.REPLACED
            ],
            "access_policy": {
                "can_publish": user_has_permission(request.user, tenant, "documents.publish"),
                "can_archive": user_has_permission(request.user, tenant, "documents.archive"),
                "can_view_restricted": user_has_permission(request.user, tenant, "documents.view_restricted"),
                "restricted_owner_override": "Document owner and uploader can download restricted files even without documents.view_restricted.",
            },
            "quota": tenant_media_quota_payload(tenant=tenant),
            "restricted_access_summary": restricted_access_summary(tenant=tenant),
            "cdn_invalidation": cdn_invalidation_policy_payload(),
            "direct_upload_events": {**direct_upload_event_policy_payload(), "signatures": direct_upload_provider_signature_policy_payload(), "event_logs": provider_event_logs_policy_payload()},
            "audit_delivery": media_audit_delivery_policy_payload(),
        })


class DocumentCategoryListCreateView(TenantListCreateView):
    model = DocumentCategory
    serializer_class = DocumentCategorySerializer
    required_permission = {"GET": "documents.view_private", "POST": "documents.upload"}
    ordering = "sequence"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = DocumentCategory.objects.filter(tenant=tenant).annotate(asset_count=Count("assets")).order_by("sequence", "name")
        is_active = self.request.query_params.get("is_active")
        if is_active in {"0", "false", "False"}:
            queryset = queryset.filter(is_active=False)
        elif is_active in {"1", "true", "True"}:
            queryset = queryset.filter(is_active=True)
        return queryset


class DocumentCategoryDetailView(TenantDetailView):
    model = DocumentCategory
    serializer_class = DocumentCategorySerializer
    required_permission = {
        "GET": "documents.view_private",
        "PATCH": "documents.upload",
        "PUT": "documents.upload",
        "DELETE": "documents.archive",
    }

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return DocumentCategory.objects.filter(tenant=tenant).annotate(asset_count=Count("assets")).order_by("sequence", "name")


class PublicDocumentsView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, tenant_slug):
        tenant = get_public_tenant_or_raise(tenant_slug)
        queryset = (
            FileAsset.objects.filter(tenant=tenant, visibility=FileAsset.Visibility.PUBLIC)
            .exclude(lifecycle_status__in=[FileAsset.LifecycleStatus.ARCHIVED, FileAsset.LifecycleStatus.REPLACED])
            .select_related("category", "document_owner")
            .order_by("category__sequence", "category__name", "original_filename")
        )
        category_key = (request.query_params.get("category") or "").strip()
        if category_key:
            queryset = queryset.filter(category__key=category_key)
        q = (request.query_params.get("q") or "").strip()
        if q:
            queryset = queryset.filter(
                Q(original_filename__icontains=q)
                | Q(mime_type__icontains=q)
                | Q(metadata__icontains=q)
                | Q(category__name__icontains=q)
            )
        record_public_analytics_event(
            tenant=tenant,
            event_type=PublicAnalyticsEvent.EventType.DOCUMENT_VIEW,
            request=request,
            path="/documents",
            canonical_url=tenant_public_url(tenant, "documents"),
            source_type="document_index",
            title="Documents",
            metadata={"category": category_key, "query": q},
        )
        categories = list(
            DocumentCategory.objects.filter(tenant=tenant, is_active=True, audience__in=[DocumentCategory.Audience.PUBLIC, DocumentCategory.Audience.COMPLIANCE])
            .annotate(asset_count=Count("assets", filter=Q(assets__visibility=FileAsset.Visibility.PUBLIC) & ~Q(assets__lifecycle_status__in=[FileAsset.LifecycleStatus.ARCHIVED, FileAsset.LifecycleStatus.REPLACED])))
            .order_by("sequence", "name")
        )
        payload = {
            "tenant": tenant.slug,
            "categories": DocumentCategorySerializer(categories, many=True, context={"request": request}).data,
            "results": PublicFileAssetSerializer(queryset[:200], many=True, context={"request": request}).data,
        }
        return public_cache_response(payload)


class MediaManagerView(APIView):
    """No-code media manager used by the website builder.

    This endpoint wraps the lower-level FileAsset API with academic website
    terminology: logo, favicon, hero banner, gallery image, prospectus,
    syllabus, tender, UGC disclosure, and similar website-facing assets.
    """

    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private", "POST": "documents.upload"}
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        tenant = get_current_tenant(request)
        queryset = _scoped_tenant_assets(request, tenant)

        visibility = (request.query_params.get("visibility") or "").strip()
        if visibility:
            queryset = queryset.filter(visibility=visibility)

        category = (request.query_params.get("category") or "").strip()
        if category:
            category_filter = Q(category__key=category)
            if _looks_uuid(category):
                category_filter |= Q(category_id=category)
            queryset = queryset.filter(category_filter)

        asset_type = (request.query_params.get("asset_type") or "").strip()
        if asset_type:
            queryset = queryset.filter(metadata__asset_type=asset_type)

        q = (request.query_params.get("q") or "").strip()
        if q:
            queryset = queryset.filter(
                Q(original_filename__icontains=q)
                | Q(mime_type__icontains=q)
                | Q(checksum__icontains=q)
                | Q(metadata__icontains=q)
                | Q(category__name__icontains=q)
            )

        limit = _safe_limit(request.query_params.get("limit"), default=120, maximum=500)
        serializer = FileAssetSerializer(queryset[:limit], many=True, context={"request": request})
        return Response({
            "tenant": tenant.slug,
            "catalog": get_media_manager_catalog(tenant),
            "categories": category_payload(tenant),
            "summary": summarize_media_assets(tenant),
            "assets": serializer.data,
        })

    def post(self, request):
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": "A file is required."})

        tenant = get_current_tenant(request)
        asset_type = asset_type_from_upload(request.data.get("asset_type"), upload.content_type or "")
        validate_asset_mime(asset_type, upload.content_type or "")

        purpose = ASSET_PURPOSE_BY_KEY[asset_type]
        lifecycle_metadata = validate_upload_guardrails(
            upload,
            asset_type=asset_type,
            allowed_mime_types=set(purpose.get("accept") or []),
        )
        requested_visibility = request.data.get("visibility") or purpose.get("recommended_visibility") or FileAsset.Visibility.TENANT_PRIVATE
        _check_visibility_change(request.user, tenant, requested_visibility)

        explicit_category = _parse_category(request.data.get("category"), tenant)
        category = category_for_asset_type(tenant, asset_type, explicit_category=explicit_category)
        if category is not None and requested_visibility == FileAsset.Visibility.TENANT_PRIVATE and category.public_by_default:
            requested_visibility = FileAsset.Visibility.PUBLIC
            _check_visibility_change(request.user, tenant, requested_visibility)

        metadata = media_metadata_payload(
            asset_type=asset_type,
            title=request.data.get("title") or "",
            alt_text=request.data.get("alt_text") or "",
            caption=request.data.get("caption") or "",
            tags=request.data.get("tags") or "",
            context=request.data.get("usage_context") or "",
            extra=_parse_metadata(request.data.get("metadata")),
        )
        metadata.update(lifecycle_metadata)
        metadata = normalize_public_asset_metadata(
            metadata,
            original_filename=upload.name,
            mime_type=upload.content_type or "",
            visibility=requested_visibility,
            purpose_label=purpose.get("label"),
        )

        check_upload_quota(tenant=tenant, size_bytes=upload.size or 0, visibility=requested_visibility, category=category, actor=request.user)

        asset = FileAsset(
            tenant=tenant,
            category=category,
            uploaded_by=request.user,
            original_filename=upload.name,
            mime_type=upload.content_type or "",
            size_bytes=upload.size or 0,
            visibility=requested_visibility,
            checksum=file_checksum(upload),
            metadata=metadata,
        )
        asset.storage_path = save_upload_for_asset(asset, upload)
        finalize_asset_image_metadata(asset)
        asset.save()
        from apps.search.services import index_public_document
        index_public_document(asset)
        create_lifecycle_event(
            asset,
            DocumentLifecycleEvent.EventType.UPLOADED,
            actor=request.user,
            after=asset_snapshot(asset),
            note="Media manager upload",
        )
        record("media.asset_uploaded", tenant=tenant, actor=request.user, obj=asset, request=request)
        record_media_billing_event(tenant=tenant, asset=asset, event_type=MediaBillingEvent.EventType.UPLOAD_BYTES, quantity=asset.size_bytes, unit="bytes", idempotency_key=f"upload:{asset.id}:v{asset.version_number}", metadata={"source": "media_manager"})
        return Response(FileAssetSerializer(asset, context={"request": request}).data, status=status.HTTP_201_CREATED)


class MediaManagerCategorySeedView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "documents.upload"}

    def post(self, request):
        tenant = get_current_tenant(request)
        keys = request.data.get("keys") if isinstance(request.data, dict) else None
        if keys is not None and not isinstance(keys, list):
            raise ValidationError({"keys": "Use a list of category keys."})
        result = ensure_recommended_categories(tenant, keys=keys)
        record("media.categories_seeded", tenant=tenant, actor=request.user, request=request, after=result)
        return Response({
            "tenant": tenant.slug,
            "result": result,
            "categories": category_payload(tenant),
            "catalog": get_media_manager_catalog(tenant),
        })


class FileAssetView(APIView):
    """GET lists tenant files; POST uploads a new local file.

    Uploads default to tenant_private visibility. The frontend may request
    public visibility only when the user has documents.publish.
    """

    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private", "POST": "documents.upload"}
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        tenant = get_current_tenant(request)
        queryset = _scoped_tenant_assets(request, tenant)

        visibility = request.query_params.get("visibility")
        if visibility:
            queryset = queryset.filter(visibility=visibility)
        category = (request.query_params.get("category") or "").strip()
        if category:
            queryset = queryset.filter(category__key=category)

        q = (request.query_params.get("q") or "").strip()
        if q:
            queryset = queryset.filter(
                Q(original_filename__icontains=q)
                | Q(mime_type__icontains=q)
                | Q(checksum__icontains=q)
                | Q(metadata__icontains=q)
            )

        limit = _safe_limit(request.query_params.get("limit"), default=100, maximum=500)
        serializer = FileAssetSerializer(queryset[:limit], many=True, context={"request": request})
        return Response(serializer.data)

    def post(self, request):
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": "A file is required."})

        tenant = get_current_tenant(request)
        requested_visibility = request.data.get("visibility") or FileAsset.Visibility.TENANT_PRIVATE
        _check_visibility_change(request.user, tenant, requested_visibility)
        lifecycle_metadata = validate_upload_guardrails(upload)

        metadata = _parse_metadata(request.data.get("metadata"))
        metadata.update(lifecycle_metadata)
        category = _parse_category(request.data.get("category"), tenant)
        if category is not None and requested_visibility == FileAsset.Visibility.TENANT_PRIVATE and category.public_by_default:
            requested_visibility = FileAsset.Visibility.PUBLIC
            _check_visibility_change(request.user, tenant, requested_visibility)
        metadata = normalize_public_asset_metadata(
            metadata,
            original_filename=upload.name,
            mime_type=upload.content_type or "",
            visibility=requested_visibility,
            purpose_label="website document",
        )
        check_upload_quota(tenant=tenant, size_bytes=upload.size or 0, visibility=requested_visibility, category=category, actor=request.user)

        asset = FileAsset(
            tenant=tenant,
            category=category,
            uploaded_by=request.user,
            original_filename=upload.name,
            mime_type=upload.content_type or "",
            size_bytes=upload.size or 0,
            visibility=requested_visibility,
            checksum=file_checksum(upload),
            metadata=metadata,
        )
        asset.storage_path = save_upload_for_asset(asset, upload)
        finalize_asset_image_metadata(asset)
        asset.save()
        from apps.search.services import index_public_document
        index_public_document(asset)
        create_lifecycle_event(
            asset,
            DocumentLifecycleEvent.EventType.UPLOADED,
            actor=request.user,
            after=asset_snapshot(asset),
            note="Document upload",
        )
        record("document.uploaded", tenant=tenant, actor=request.user, obj=asset, request=request)
        record_media_billing_event(tenant=tenant, asset=asset, event_type=MediaBillingEvent.EventType.UPLOAD_BYTES, quantity=asset.size_bytes, unit="bytes", idempotency_key=f"upload:{asset.id}:v{asset.version_number}", metadata={"source": "document_upload"})
        serializer = FileAssetSerializer(asset, context={"request": request})
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class FileAssetDetailView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {
        "GET": "documents.view_private",
        "PATCH": "documents.upload",
        "PUT": "documents.upload",
        "DELETE": "documents.archive",
    }

    def get_object(self, request, pk):
        tenant = get_current_tenant(request)
        asset = _scoped_tenant_assets(request, tenant).filter(pk=pk).first()
        if asset is None:
            raise NotFound("Document not found for this institution.")
        return asset

    def get(self, request, pk):
        asset = self.get_object(request, pk)
        return Response(FileAssetSerializer(asset, context={"request": request}).data)

    def patch(self, request, pk):
        asset = self.get_object(request, pk)
        serializer = FileAssetUpdateSerializer(asset, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)

        tenant = get_current_tenant(request)
        before = asset_snapshot(asset)
        requested_visibility = serializer.validated_data.get("visibility")
        visibility_changed = False
        if requested_visibility and requested_visibility != asset.visibility:
            _check_visibility_change(request.user, tenant, requested_visibility)
            change_asset_visibility(asset, requested_visibility)
            visibility_changed = True

        update_fields = []
        if "category" in serializer.validated_data:
            asset.category = serializer.validated_data["category"]
            update_fields.append("category")
        if "metadata" in serializer.validated_data:
            asset.metadata = _merge_preserved_metadata(asset.metadata, serializer.validated_data["metadata"])
            update_fields.append("metadata")
        for field in ["document_owner", "review_due_at", "expires_at", "lifecycle_status"]:
            if field in serializer.validated_data:
                setattr(asset, field, serializer.validated_data[field])
                update_fields.append(field)

        normalized_metadata = normalize_public_asset_metadata(
            asset.metadata,
            original_filename=asset.original_filename,
            mime_type=asset.mime_type,
            visibility=asset.visibility,
            purpose_label="website document",
        )
        if normalized_metadata != asset.metadata:
            asset.metadata = normalized_metadata
            if "metadata" not in update_fields:
                update_fields.append("metadata")

        if "lifecycle_status" not in serializer.validated_data:
            changed = refresh_asset_lifecycle_status(asset, save=False)
            if changed and "lifecycle_status" not in update_fields:
                update_fields.append("lifecycle_status")

        if update_fields:
            asset.save(update_fields=[*dict.fromkeys(update_fields), "updated_at"])
            if any(field in update_fields for field in ["metadata", "category", "document_owner", "review_due_at", "expires_at", "lifecycle_status"]):
                mark_file_asset_sample_reviewed(
                    asset,
                    request.user,
                    reason="Sample document metadata/governance reviewed in document manager.",
                )

        event_type = DocumentLifecycleEvent.EventType.VISIBILITY_CHANGED if visibility_changed else DocumentLifecycleEvent.EventType.UPDATED
        create_lifecycle_event(
            asset,
            event_type,
            actor=request.user,
            before=before,
            after=asset_snapshot(asset),
            note="Document governance updated",
        )
        from apps.search.services import index_public_document
        index_public_document(asset)
        record("document.updated", tenant=tenant, actor=request.user, obj=asset, request=request)
        return Response(FileAssetSerializer(asset, context={"request": request}).data)

    def delete(self, request, pk):
        asset = self.get_object(request, pk)
        usage = asset_usage_payload(asset)
        if not usage["can_delete"]:
            raise ValidationError({"detail": "This document is still referenced and cannot be deleted safely.", "usage": usage})
        _ensure_not_attached(asset)
        tenant = get_current_tenant(request)
        delete_asset_file(asset)
        record("document.deleted", tenant=tenant, actor=request.user, obj=asset, request=request, before=asset_snapshot(asset))
        asset.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class FileAssetReplaceView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "documents.upload"}
    parser_classes = [MultiPartParser, FormParser]

    def get_object(self, request, pk):
        tenant = get_current_tenant(request)
        asset = _scoped_tenant_assets(request, tenant).filter(pk=pk).first()
        if asset is None:
            raise NotFound("Document not found for this institution.")
        return asset

    def post(self, request, pk):
        asset = self.get_object(request, pk)
        tenant = get_current_tenant(request)
        if asset.visibility == FileAsset.Visibility.PUBLIC:
            _check_visibility_change(request.user, tenant, FileAsset.Visibility.PUBLIC)
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": "A replacement file is required."})

        current_metadata = asset.metadata if isinstance(asset.metadata, dict) else {}
        lifecycle_metadata = validate_upload_guardrails(upload, asset_type=current_metadata.get("asset_type"))
        metadata = _parse_metadata(request.data.get("metadata"))
        preserve_public_url = _parse_bool(request.data.get("preserve_public_url"), default=True)
        change_reason = str(request.data.get("change_reason") or "")

        check_upload_quota(tenant=tenant, size_bytes=upload.size or 0, visibility=asset.visibility, category=asset.category, replacing_asset=asset, actor=request.user)

        asset, _previous_version = replace_asset_file(
            asset,
            upload,
            actor=request.user,
            metadata=metadata,
            lifecycle_metadata=lifecycle_metadata,
            preserve_public_url=preserve_public_url,
            change_reason=change_reason,
        )

        mark_file_asset_sample_reviewed(
            asset,
            request.user,
            reason="Sample document or gallery placeholder file replaced.",
        )
        if asset.visibility == FileAsset.Visibility.PUBLIC:
            queue_cdn_invalidation_for_asset(asset, actor=request.user, reason="Public document replaced.")

        from apps.search.services import index_public_document

        index_public_document(asset)
        record("document.file_replaced", tenant=tenant, actor=request.user, obj=asset, request=request)
        return Response(FileAssetSerializer(asset, context={"request": request}).data)


class FileAssetDownloadView(APIView):
    """Return an authorised URL for non-public files and audit the access.

    Local storage cannot enforce signed URLs, but this API boundary is the place
    where S3/GCS signed URL generation will be connected in production.
    """

    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private"}

    def get(self, request, pk):
        tenant = get_current_tenant(request)
        asset = _scoped_tenant_assets(request, tenant).filter(pk=pk).first()
        if asset is None:
            raise NotFound("Document not found for this institution.")
        if asset.lifecycle_status == FileAsset.LifecycleStatus.ARCHIVED:
            raise PermissionDenied("Archived documents cannot be downloaded from the active library.")
        _check_restricted_download_access(request.user, tenant, asset)
        access = asset_access_url_payload(asset, request=request, disposition=request.query_params.get("disposition") or "inline")
        if not access.get("url") and access.get("provider_status") != "signed_url_pending":
            raise NotFound("No downloadable file is currently available for this document.")
        create_lifecycle_event(
            asset,
            DocumentLifecycleEvent.EventType.DOWNLOADED,
            actor=request.user,
            after={
                "visibility": asset.visibility,
                "storage_path": asset.storage_path,
                "storage_backend": asset.storage_backend,
                "provider_status": access.get("provider_status"),
            },
            note="Document download URL requested",
        )
        record("document.downloaded", tenant=tenant, actor=request.user, obj=asset, request=request)
        return Response({
            "id": str(asset.id),
            "visibility": asset.visibility,
            "lifecycle_status": asset.lifecycle_status,
            **access,
        })


class FileAssetUsageView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private"}

    def get(self, request, pk):
        tenant = get_current_tenant(request)
        asset = _scoped_tenant_assets(request, tenant).filter(pk=pk).first()
        if asset is None:
            raise NotFound("Document not found for this institution.")
        return Response(asset_usage_payload(asset))


class FileAssetArchiveView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "documents.archive"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        asset = _scoped_tenant_assets(request, tenant).filter(pk=pk).first()
        if asset is None:
            raise NotFound("Document not found for this institution.")
        usage = asset_usage_payload(asset)
        force = _parse_bool(request.data.get("force") if isinstance(request.data, dict) else None, default=False)
        if not usage["can_archive"] and not force:
            raise ValidationError({"detail": "This document is still referenced and cannot be archived safely.", "usage": usage})
        before = asset_snapshot(asset)
        cleanup_asset_derivatives(asset, actor=request.user, save=True, reason="archive")
        apply_archive_retention(asset)
        asset.save(update_fields=["lifecycle_status", "archived_at", "archive_retention_until", "metadata", "updated_at"])
        create_lifecycle_event(
            asset,
            DocumentLifecycleEvent.EventType.ARCHIVED,
            actor=request.user,
            before=before,
            after=asset_snapshot(asset),
            note="Document archived from document manager.",
        )
        from apps.search.services import index_public_document
        index_public_document(asset)
        record("document.archived", tenant=tenant, actor=request.user, obj=asset, request=request, before=before, after=asset_snapshot(asset))
        return Response(FileAssetSerializer(asset, context={"request": request}).data)


class DocumentMaintenanceView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private", "POST": "documents.upload"}

    def get(self, request):
        tenant = get_current_tenant(request)
        payload = media_maintenance_payload(tenant=tenant)
        payload["jobs"] = media_job_summary(tenant=tenant)
        return Response(payload)

    def post(self, request):
        tenant = get_current_tenant(request)
        action = (request.data.get("action") if isinstance(request.data, dict) else "") or "inspect_storage"
        force = _parse_bool(request.data.get("force") if isinstance(request.data, dict) else None, default=False)
        fix = _parse_bool(request.data.get("fix") if isinstance(request.data, dict) else None, default=False)
        try:
            if action == "purge_archived_files":
                if not user_has_permission(request.user, tenant, "documents.archive"):
                    raise PermissionDenied("You do not have permission to purge archived media files.")
                result = {"action": action, **purge_archived_asset_files(tenant=tenant, actor=request.user, force=force)}
            else:
                result = run_media_maintenance_action(action, tenant=tenant, actor=request.user, force=force, fix=fix)
        except ValueError as exc:
            raise ValidationError({"action": str(exc)})
        record("document.media_maintenance", tenant=tenant, actor=request.user, request=request, after=result)
        maintenance = media_maintenance_payload(tenant=tenant)
        maintenance["jobs"] = media_job_summary(tenant=tenant)
        return Response({"result": result, "maintenance": maintenance})


class MediaStorageHealthView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private"}

    def get(self, request):
        payload = media_storage_health_payload()
        tenant = get_current_tenant(request)
        payload["tenant"] = tenant.slug if tenant else None
        return Response(payload)


class DirectUploadSessionListCreateView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private", "POST": "documents.upload"}

    def get(self, request):
        tenant = get_current_tenant(request)
        queryset = direct_upload_sessions_queryset(tenant=tenant)
        status_filter = (request.query_params.get("status") or "").strip()
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        limit = _safe_limit(request.query_params.get("limit"), default=40, maximum=200)
        return Response({
            "storage_health": media_storage_health_payload(),
            "provider_events": direct_upload_event_policy_payload(),
            "results": DirectUploadSessionSerializer(queryset[:limit], many=True, context={"request": request}).data,
        })

    def post(self, request):
        tenant = get_current_tenant(request)
        visibility = request.data.get("visibility") or FileAsset.Visibility.TENANT_PRIVATE
        _check_visibility_change(request.user, tenant, visibility)
        category = _parse_category(request.data.get("category"), tenant)
        metadata = _parse_metadata(request.data.get("metadata"))
        try:
            session = prepare_direct_upload_session(
                tenant=tenant,
                actor=request.user,
                original_filename=str(request.data.get("original_filename") or ""),
                mime_type=str(request.data.get("mime_type") or ""),
                size_bytes=int(request.data.get("size_bytes") or 0),
                visibility=visibility,
                category=category,
                metadata=metadata,
            )
        except ValueError as exc:
            raise ValidationError({"detail": str(exc)})
        record("document.direct_upload_prepared", tenant=tenant, actor=request.user, request=request, after={"session_id": str(session.id), "status": session.status, "provider": session.provider})
        response_status = status.HTTP_201_CREATED if session.status == DirectUploadSession.Status.PREPARED else status.HTTP_202_ACCEPTED
        return Response(DirectUploadSessionSerializer(session, context={"request": request}).data, status=response_status)


class DirectUploadSessionCompleteView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "documents.upload"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        session = direct_upload_sessions_queryset(tenant=tenant).filter(pk=pk).first()
        if session is None:
            raise NotFound("Direct-upload session not found for this institution.")
        if session.visibility == FileAsset.Visibility.PUBLIC:
            _check_visibility_change(request.user, tenant, FileAsset.Visibility.PUBLIC)
        asset = complete_direct_upload_session(session, actor=request.user)
        from apps.search.services import index_public_document

        index_public_document(asset)
        record("document.direct_upload_completed", tenant=tenant, actor=request.user, obj=asset, request=request, after={"session_id": str(session.id)})
        record_media_billing_event(tenant=tenant, asset=asset, event_type=MediaBillingEvent.EventType.UPLOAD_BYTES, quantity=asset.size_bytes, unit="bytes", idempotency_key=f"direct-upload:{session.id}", metadata={"source": "direct_upload", "session_id": str(session.id)})
        return Response({
            "session": DirectUploadSessionSerializer(session, context={"request": request}).data,
            "asset": FileAssetSerializer(asset, context={"request": request}).data,
        })


class DocumentLifecycleAuditView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private"}

    def get(self, request):
        tenant = get_current_tenant(request)
        queryset = (
            DocumentLifecycleEvent.objects.filter(tenant=tenant)
            .select_related("asset", "actor")
            .order_by("-created_at")
        )
        event_type = (request.query_params.get("event_type") or "").strip()
        if event_type:
            queryset = queryset.filter(event_type=event_type)
        asset_id = (request.query_params.get("asset") or "").strip()
        if asset_id and _looks_uuid(asset_id):
            queryset = queryset.filter(asset_id=asset_id)
        q = (request.query_params.get("q") or "").strip()
        if q:
            queryset = queryset.filter(
                Q(asset__original_filename__icontains=q)
                | Q(note__icontains=q)
                | Q(actor__email__icontains=q)
            )
        limit = _safe_limit(request.query_params.get("limit"), default=120, maximum=1000)
        rows = list(queryset[:limit])
        if (request.query_params.get("format") or "").lower() == "csv":
            return _lifecycle_events_csv(rows)
        return Response({
            "tenant": tenant.slug,
            "event_type_options": [{"key": key, "label": label} for key, label in DocumentLifecycleEvent.EventType.choices],
            "results": DocumentLifecycleEventSerializer(rows, many=True, context={"request": request}).data,
        })


class TenantMediaQuotaView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private", "PATCH": "documents.upload", "PUT": "documents.upload"}

    def get(self, request):
        tenant = get_current_tenant(request)
        row = TenantMediaQuota.objects.filter(tenant=tenant).first()
        return Response({
            "quota": tenant_media_quota_payload(tenant=tenant),
            "policy_row": TenantMediaQuotaSerializer(row, context={"request": request}).data if row else None,
        })

    def patch(self, request):
        tenant = get_current_tenant(request)
        row, _created = TenantMediaQuota.objects.get_or_create(tenant=tenant)
        serializer = TenantMediaQuotaSerializer(row, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=tenant)
        record("document.media_quota_updated", tenant=tenant, actor=request.user, request=request, after=serializer.data)
        return Response({"quota": tenant_media_quota_payload(tenant=tenant), "policy_row": serializer.data})


class MediaAnalyticsView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private"}

    def get(self, request):
        tenant = get_current_tenant(request)
        days = _safe_limit(request.query_params.get("days"), default=30, maximum=365)
        payload = media_analytics_payload(tenant=tenant, days=days)
        if (request.query_params.get("format") or "").lower() == "csv":
            return media_analytics_csv_response(payload)
        return Response(payload)


class MediaAuditReportView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private"}

    def get(self, request):
        tenant = get_current_tenant(request)
        days = _safe_limit(request.query_params.get("days"), default=30, maximum=365)
        payload = media_audit_report_payload(tenant=tenant, days=days)
        if (request.query_params.get("format") or "").lower() == "csv":
            return media_audit_report_csv_response(payload)
        return Response(payload)


class BulkDocumentActionView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "documents.upload"}

    def post(self, request):
        tenant = get_current_tenant(request)
        if not isinstance(request.data, dict):
            raise ValidationError({"detail": "JSON payload is required."})
        action = str(request.data.get("action") or "").strip().lower()
        asset_ids = request.data.get("asset_ids") or []
        if not isinstance(asset_ids, list) or not asset_ids:
            raise ValidationError({"asset_ids": "Provide a non-empty list of document IDs."})
        queryset = _scoped_tenant_assets(request, tenant).filter(id__in=asset_ids)
        assets = list(queryset)
        if len(assets) != len(set(str(item) for item in asset_ids)):
            raise ValidationError({"asset_ids": "One or more documents were not found for this institution."})
        force = _parse_bool(request.data.get("force"), default=False)
        result = {"action": action, "requested": len(asset_ids), "updated": 0, "skipped": [], "errors": []}

        if action in {"update", "reassign_owner_category"}:
            category = _parse_category(request.data.get("category"), tenant) if "category" in request.data else None
            owner = _parse_owner(request.data.get("document_owner"), tenant) if "document_owner" in request.data else None
            visibility = request.data.get("visibility")
            lifecycle_status = request.data.get("lifecycle_status")
            if visibility:
                _check_visibility_change(request.user, tenant, visibility)
            for asset in assets:
                before = asset_snapshot(asset)
                update_fields = []
                if "category" in request.data:
                    asset.category = category
                    update_fields.append("category")
                if "document_owner" in request.data:
                    asset.document_owner = owner
                    update_fields.append("document_owner")
                if visibility and visibility != asset.visibility:
                    change_asset_visibility(asset, visibility)
                    if asset.visibility == FileAsset.Visibility.PUBLIC:
                        queue_cdn_invalidation_for_asset(asset, actor=request.user, reason="Bulk visibility/category update.")
                if lifecycle_status:
                    if lifecycle_status == FileAsset.LifecycleStatus.REPLACED:
                        raise ValidationError({"lifecycle_status": "Use the replace workflow for replaced documents."})
                    asset.lifecycle_status = lifecycle_status
                    update_fields.append("lifecycle_status")
                if update_fields:
                    asset.save(update_fields=[*dict.fromkeys(update_fields), "updated_at"])
                create_lifecycle_event(asset, DocumentLifecycleEvent.EventType.BULK_UPDATED, actor=request.user, before=before, after=asset_snapshot(asset), note="Bulk document governance update.")
                result["updated"] += 1

        elif action == "archive":
            if not user_has_permission(request.user, tenant, "documents.archive"):
                raise PermissionDenied("You do not have permission to archive documents.")
            for asset in assets:
                usage = asset_usage_payload(asset)
                if not usage["can_archive"] and not force:
                    result["skipped"].append({"id": str(asset.id), "reason": "referenced", "usage": usage})
                    continue
                before = asset_snapshot(asset)
                cleanup_asset_derivatives(asset, actor=request.user, save=True, reason="bulk_archive")
                apply_archive_retention(asset)
                asset.save(update_fields=["lifecycle_status", "archived_at", "archive_retention_until", "metadata", "updated_at"])
                create_lifecycle_event(asset, DocumentLifecycleEvent.EventType.BULK_ARCHIVED, actor=request.user, before=before, after=asset_snapshot(asset), note="Bulk document archive.")
                result["updated"] += 1

        elif action in {"queue_derivatives", "retry_derivatives"}:
            for asset in assets:
                if not (asset.mime_type or "").lower().startswith("image/"):
                    result["skipped"].append({"id": str(asset.id), "reason": "not_image"})
                    continue
                queue_result = queue_asset_derivatives(asset, actor=request.user, force=force or action == "retry_derivatives")
                result["updated"] += int(queue_result.get("variant_count") or 0)
        elif action == "create_derivative_jobs":
            for asset in assets:
                if not (asset.mime_type or "").lower().startswith("image/"):
                    result["skipped"].append({"id": str(asset.id), "reason": "not_image"})
                    continue
                job = enqueue_media_job(job_type=MediaJob.JobType.DERIVATIVE_GENERATE, asset=asset, actor=request.user, payload={"force": force, "source": "bulk_action"}, priority=45)
                result.setdefault("jobs", []).append(str(job.id))
                result["updated"] += 1
        else:
            raise ValidationError({"action": "Unsupported bulk action."})

        record("document.bulk_action", tenant=tenant, actor=request.user, request=request, after=result)
        return Response({"result": result, "documents": FileAssetSerializer(_scoped_tenant_assets(request, tenant).filter(id__in=[asset.id for asset in assets]), many=True, context={"request": request}).data})


class DirectUploadSessionVerifyView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "documents.upload"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        session = direct_upload_sessions_queryset(tenant=tenant).filter(pk=pk).first()
        if session is None:
            raise NotFound("Direct-upload session not found for this institution.")
        verification = verify_direct_upload_object(session)
        session.refresh_from_db()
        return Response({"verification": verification, "session": DirectUploadSessionSerializer(session, context={"request": request}).data})


class DirectUploadScanCallbackView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "documents.upload"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        expected_token = getattr(settings, "MEDIA_SCAN_CALLBACK_SHARED_SECRET", "")
        if expected_token and request.headers.get("X-Media-Scan-Token") != expected_token:
            raise PermissionDenied("Invalid media scan callback token.")
        session = direct_upload_sessions_queryset(tenant=tenant).filter(pk=pk).first()
        if session is None:
            raise NotFound("Direct-upload session not found for this institution.")
        session = record_direct_upload_scan_callback(
            session,
            status=str(request.data.get("scan_status") or request.data.get("status") or ""),
            engine=str(request.data.get("engine") or ""),
            reference=str(request.data.get("reference") or ""),
            metadata=request.data.get("metadata") if isinstance(request.data.get("metadata"), dict) else {},
        )
        return Response(DirectUploadSessionSerializer(session, context={"request": request}).data)


class CDNInvalidationListView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private", "POST": "documents.upload"}

    def get(self, request):
        tenant = get_current_tenant(request)
        queryset = cdn_invalidation_queryset(tenant=tenant)
        status_filter = (request.query_params.get("status") or "").strip()
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        limit = _safe_limit(request.query_params.get("limit"), default=50, maximum=300)
        return Response({"policy": cdn_invalidation_policy_payload(), "results": CDNInvalidationRequestSerializer(queryset[:limit], many=True, context={"request": request}).data})

    def post(self, request):
        tenant = get_current_tenant(request)
        asset_id = str(request.data.get("asset") or request.data.get("asset_id") or "")
        if not _looks_uuid(asset_id):
            raise ValidationError({"asset": "A document ID is required."})
        asset = _scoped_tenant_assets(request, tenant).filter(pk=asset_id).first()
        if asset is None:
            raise NotFound("Document not found for this institution.")
        queued = queue_cdn_invalidation_for_asset(asset, actor=request.user, reason=str(request.data.get("reason") or "Manual CDN invalidation."))
        if queued is None:
            raise ValidationError({"detail": "Only public documents can be invalidated through CDN."})
        return Response(CDNInvalidationRequestSerializer(queued, context={"request": request}).data, status=status.HTTP_201_CREATED)


class CDNInvalidationProcessView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "documents.upload"}

    def post(self, request):
        tenant = get_current_tenant(request)
        limit = _safe_limit(request.data.get("limit") if isinstance(request.data, dict) else None, default=25, maximum=200)
        return Response(process_cdn_invalidation_requests(tenant=tenant, limit=limit))


class RestrictedDocumentAccessListCreateView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private", "POST": "documents.view_private"}

    def get(self, request, pk=None):
        tenant = get_current_tenant(request)
        asset = None
        if pk is not None:
            asset = _scoped_tenant_assets(request, tenant).filter(pk=pk).first()
            if asset is None:
                raise NotFound("Document not found for this institution.")
        queryset = restricted_access_queryset(tenant=tenant, asset=asset)
        status_filter = (request.query_params.get("status") or "").strip()
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        limit = _safe_limit(request.query_params.get("limit"), default=80, maximum=300)
        return Response({"summary": restricted_access_summary(tenant=tenant), "results": RestrictedDocumentAccessGrantSerializer(queryset[:limit], many=True, context={"request": request}).data})

    def post(self, request, pk=None):
        tenant = get_current_tenant(request)
        asset_id = pk or request.data.get("asset") or request.data.get("asset_id")
        asset = _scoped_tenant_assets(request, tenant).filter(pk=asset_id).first()
        if asset is None:
            raise NotFound("Document not found for this institution.")
        grant = request_restricted_access(asset=asset, actor=request.user, reason=str(request.data.get("reason") or ""))
        record("document.restricted_access_requested", tenant=tenant, actor=request.user, obj=asset, request=request, after={"grant_id": str(grant.id)})
        return Response(RestrictedDocumentAccessGrantSerializer(grant, context={"request": request}).data, status=status.HTTP_201_CREATED)


class RestrictedDocumentAccessReviewView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "documents.view_restricted"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        grant = restricted_access_queryset(tenant=tenant).filter(pk=pk).first()
        if grant is None:
            raise NotFound("Restricted-access request not found for this institution.")
        expires_at = _parse_datetime(request.data.get("expires_at")) if isinstance(request.data, dict) else None
        grant = review_restricted_access(
            grant=grant,
            actor=request.user,
            decision=str(request.data.get("decision") or ""),
            review_note=str(request.data.get("review_note") or ""),
            expires_at=expires_at,
        )
        record("document.restricted_access_reviewed", tenant=tenant, actor=request.user, obj=grant.asset, request=request, after={"grant_id": str(grant.id), "status": grant.status})
        return Response(RestrictedDocumentAccessGrantSerializer(grant, context={"request": request}).data)


class FileAssetDerivativeQueueView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "documents.upload"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        asset = _scoped_tenant_assets(request, tenant).filter(pk=pk).first()
        if asset is None:
            raise NotFound("Document not found for this institution.")
        force = _parse_bool(request.data.get("force") if isinstance(request.data, dict) else None, default=False)
        result = queue_asset_derivatives(asset, actor=request.user, force=force)
        record("document.derivatives_queued", tenant=tenant, actor=request.user, obj=asset, request=request, after=result)
        return Response({"asset": FileAssetSerializer(asset, context={"request": request}).data, "result": result})


class FileAssetDerivativeGenerateView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "documents.upload"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        asset = _scoped_tenant_assets(request, tenant).filter(pk=pk).first()
        if asset is None:
            raise NotFound("Document not found for this institution.")
        force = _parse_bool(request.data.get("force") if isinstance(request.data, dict) else None, default=False)
        result = generate_asset_derivatives(asset, actor=request.user, force=force)
        asset.refresh_from_db(fields=["metadata", "updated_at"])
        record("document.derivatives_generated", tenant=tenant, actor=request.user, obj=asset, request=request, after=result)
        return Response({"asset": FileAssetSerializer(asset, context={"request": request}).data, "result": result})


class FileAssetDerivativeJobView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "documents.upload"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        asset = _scoped_tenant_assets(request, tenant).filter(pk=pk).first()
        if asset is None:
            raise NotFound("Document not found for this institution.")
        force = _parse_bool(request.data.get("force") if isinstance(request.data, dict) else None, default=False)
        queue_first = _parse_bool(request.data.get("queue_first") if isinstance(request.data, dict) else None, default=True)
        job = enqueue_media_job(
            job_type=MediaJob.JobType.DERIVATIVE_GENERATE,
            asset=asset,
            actor=request.user,
            payload={"force": force, "queue_first": queue_first},
            priority=40,
        )
        record("document.derivative_job_queued", tenant=tenant, actor=request.user, obj=asset, request=request, after={"job_id": str(job.id)})
        return Response({"job": MediaJobSerializer(job, context={"request": request}).data}, status=status.HTTP_201_CREATED)


class MediaJobListView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private"}

    def get(self, request):
        tenant = get_current_tenant(request)
        queryset = media_jobs_queryset(tenant=tenant)
        job_status = (request.query_params.get("status") or "").strip()
        if job_status:
            queryset = queryset.filter(status=job_status)
        asset_id = (request.query_params.get("asset") or "").strip()
        if asset_id and _looks_uuid(asset_id):
            queryset = queryset.filter(asset_id=asset_id)
        limit = _safe_limit(request.query_params.get("limit"), default=80, maximum=300)
        return Response({
            "summary": media_job_summary(tenant=tenant),
            "results": MediaJobSerializer(queryset[:limit], many=True, context={"request": request}).data,
        })


class MediaJobRetryView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "documents.upload"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        job = media_jobs_queryset(tenant=tenant).filter(pk=pk).first()
        if job is None:
            raise NotFound("Media job not found for this institution.")
        try:
            retry_media_job(job, actor=request.user)
        except ValueError as exc:
            raise ValidationError({"detail": str(exc)})
        job.refresh_from_db()
        record("document.media_job_retried", tenant=tenant, actor=request.user, request=request, after={"job_id": str(job.id)})
        return Response(MediaJobSerializer(job, context={"request": request}).data)


class MediaJobRunView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "documents.upload"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        job = media_jobs_queryset(tenant=tenant).filter(pk=pk).first()
        if job is None:
            raise NotFound("Media job not found for this institution.")
        job = run_media_job(job, actor=request.user)
        record("document.media_job_run", tenant=tenant, actor=request.user, request=request, after={"job_id": str(job.id), "status": job.status})
        return Response(MediaJobSerializer(job, context={"request": request}).data)


class PublicDocumentDownloadView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, tenant_slug, pk):
        tenant = get_public_tenant_or_raise(tenant_slug)
        asset = (
            FileAsset.objects.filter(
                tenant=tenant,
                pk=pk,
                visibility=FileAsset.Visibility.PUBLIC,
            )
            .exclude(lifecycle_status__in=[FileAsset.LifecycleStatus.ARCHIVED, FileAsset.LifecycleStatus.REPLACED])
            .select_related("tenant", "category", "document_owner")
            .first()
        )
        if asset is None:
            raise NotFound("Public document not found.")
        access = asset_access_url_payload(asset, request=request, disposition=request.query_params.get("disposition") or "inline")
        if not access.get("url"):
            raise NotFound("No public downloadable file is currently available for this document.")
        FileAsset.objects.filter(pk=asset.pk).update(
            public_download_count=F("public_download_count") + 1,
            last_public_downloaded_at=timezone.now(),
        )
        asset.refresh_from_db(fields=["public_download_count", "last_public_downloaded_at"])
        record_media_billing_event(tenant=tenant, asset=asset, event_type=MediaBillingEvent.EventType.PUBLIC_DOWNLOAD, quantity=1, unit="download", idempotency_key=f"public-download:{asset.id}:{asset.public_download_count}", metadata={"provider_status": access.get("provider_status")})
        record_public_analytics_event(
            tenant=tenant,
            event_type=PublicAnalyticsEvent.EventType.DOCUMENT_DOWNLOAD,
            request=request,
            path=f"/documents#document-{asset.id}",
            canonical_url=tenant_public_url(tenant, f"documents#document-{asset.id}"),
            source_type="document",
            source_id=asset.id,
            title=(asset.metadata or {}).get("title") if isinstance(asset.metadata, dict) else asset.original_filename,
            metadata={"filename": asset.original_filename, "mime_type": asset.mime_type, "provider_status": access.get("provider_status")},
        )
        create_lifecycle_event(
            asset,
            DocumentLifecycleEvent.EventType.PUBLIC_DOWNLOADED,
            after={
                "visibility": asset.visibility,
                "public_download_count": asset.public_download_count,
                "provider_status": access.get("provider_status"),
            },
            note="Public document download URL requested.",
        )
        payload = {
            "id": str(asset.id),
            "title": (asset.metadata or {}).get("title") if isinstance(asset.metadata, dict) else asset.original_filename,
            "original_filename": asset.original_filename,
            "mime_type": asset.mime_type,
            "size_bytes": asset.size_bytes,
            "public_download_count": asset.public_download_count,
            "last_public_downloaded_at": asset.last_public_downloaded_at.isoformat() if asset.last_public_downloaded_at else None,
            "url": access.get("url"),
            "provider_status": access.get("provider_status"),
            "signed": access.get("signed", False),
            "expires_at": access.get("expires_at"),
            "expires_in_seconds": access.get("expires_in_seconds"),
        }
        if (request.query_params.get("response") or "").lower() == "json":
            return Response(payload)
        return HttpResponseRedirect(access["url"])


class DocumentReviewReminderView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private", "POST": "documents.upload"}

    def get(self, request):
        tenant = get_current_tenant(request)
        window_days = _safe_limit(request.query_params.get("window_days"), default=int(getattr(settings, "DOCUMENT_REVIEW_REMINDER_WINDOW_DAYS", 14)), maximum=365)
        result = send_document_review_reminders(tenant=tenant, window_days=window_days, dry_run=True).as_dict()
        return Response(result)

    def post(self, request):
        tenant = get_current_tenant(request)
        window_days = _safe_limit(request.data.get("window_days") if isinstance(request.data, dict) else None, default=int(getattr(settings, "DOCUMENT_REVIEW_REMINDER_WINDOW_DAYS", 14)), maximum=365)
        dry_run = _parse_bool(request.data.get("dry_run") if isinstance(request.data, dict) else None, default=False)
        result = send_document_review_reminders(tenant=tenant, window_days=window_days, dry_run=dry_run).as_dict()
        record("document.review_reminders", tenant=tenant, actor=request.user, request=request, after=result)
        return Response(result)


class DocumentMetadataImportExportView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private", "POST": "documents.upload"}
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        tenant = get_current_tenant(request)
        if (request.query_params.get("template") or "").lower() in {"1", "true", "yes"}:
            return metadata_template_csv_response()
        queryset = _scoped_tenant_assets(request, tenant)
        visibility = (request.query_params.get("visibility") or "").strip()
        if visibility:
            queryset = queryset.filter(visibility=visibility)
        category = (request.query_params.get("category") or "").strip()
        if category:
            queryset = queryset.filter(category__key=category)
        lifecycle_status = (request.query_params.get("lifecycle_status") or "").strip()
        if lifecycle_status:
            queryset = queryset.filter(lifecycle_status=lifecycle_status)
        q = (request.query_params.get("q") or "").strip()
        if q:
            queryset = queryset.filter(Q(original_filename__icontains=q) | Q(metadata__icontains=q) | Q(category__name__icontains=q))
        limit = _safe_limit(request.query_params.get("limit"), default=1000, maximum=5000)
        rows = list(queryset[:limit])
        response = export_document_metadata_csv_response(rows, actor=request.user)
        # Lifecycle events require an asset row. Record the export against the
        # first exported asset so tenant admins see the action in media audit.
        if rows:
            create_lifecycle_event(
                rows[0],
                DocumentLifecycleEvent.EventType.METADATA_EXPORTED,
                actor=request.user,
                after={"exported_count": len(rows), "filters": {"visibility": visibility, "category": category, "lifecycle_status": lifecycle_status, "q": q}},
                note="Document metadata exported to CSV.",
            )
        record("document.metadata_exported", tenant=tenant, actor=request.user, request=request, after={"count": len(rows)})
        return response

    def post(self, request):
        tenant = get_current_tenant(request)
        upload = request.FILES.get("file")
        if upload is None:
            raise ValidationError({"file": "Upload the CSV file exported from document metadata."})
        dry_run = _parse_bool(request.data.get("dry_run") if isinstance(request.data, dict) else None, default=False)
        force = _parse_bool(request.data.get("force") if isinstance(request.data, dict) else None, default=False)
        result = import_document_metadata_csv(tenant=tenant, actor=request.user, content=upload, dry_run=dry_run, force=force).as_dict()
        record("document.metadata_imported", tenant=tenant, actor=request.user, request=request, after=result)
        return Response(result)


class MediaProviderChecklistView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private"}

    def get(self, request):
        tenant = get_current_tenant(request)
        payload = media_provider_setup_checklist(tenant=tenant)
        return Response(payload)


class DirectUploadProviderEventWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        if not bool(getattr(settings, "MEDIA_DIRECT_UPLOAD_EVENT_WEBHOOK_ENABLED", False)):
            raise PermissionDenied("Direct-upload provider event webhook is disabled.")
        provided = request.headers.get("X-Media-Direct-Upload-Event-Token") or request.query_params.get("token")
        raw_body = getattr(getattr(request, "_request", request), "body", b"")
        payload = request.data if isinstance(request.data, dict) else {}
        signature = validate_direct_upload_provider_webhook_signature(request=request, payload=payload, raw_body=raw_body).as_dict()
        result = process_and_log_provider_event(payload=payload, secret=provided, signature_result=signature)
        asset_id = result.get("asset_id")
        if asset_id:
            from apps.search.services import index_public_document
            asset = FileAsset.objects.filter(pk=asset_id).first()
            if asset is not None:
                index_public_document(asset)
                record_media_billing_event(tenant=asset.tenant, asset=asset, event_type=MediaBillingEvent.EventType.UPLOAD_BYTES, quantity=asset.size_bytes, unit="bytes", idempotency_key=f"direct-upload-provider-event:{result.get('session_id')}", metadata={"source": "direct_upload_provider_event", "event_log_id": result.get("event_log_id")})
        return Response(result)




class DirectUploadProviderEventLogView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private", "POST": "documents.upload"}

    def get(self, request):
        tenant = get_current_tenant(request)
        status_filter = (request.query_params.get("status") or "").strip()
        limit = _safe_limit(request.query_params.get("limit"), default=50, maximum=500)
        queryset = provider_event_logs_queryset(tenant=tenant, status=status_filter)
        rows = list(queryset[:limit])
        summary = dict(
            DirectUploadProviderEventLog.objects.filter(tenant=tenant)
            .values_list("status")
            .annotate(count=Count("id"))
        )
        return Response({
            "policy": provider_event_logs_policy_payload(),
            "signature_policy": direct_upload_provider_signature_policy_payload(),
            "summary": summary,
            "results": DirectUploadProviderEventLogSerializer(rows, many=True, context={"request": request}).data,
        })

    def post(self, request):
        tenant = get_current_tenant(request)
        log_id = request.data.get("event_log_id") if isinstance(request.data, dict) else None
        if not log_id:
            raise ValidationError({"event_log_id": "Select a provider event log to replay."})
        log = provider_event_logs_queryset(tenant=tenant).filter(pk=log_id).first()
        if log is None:
            raise NotFound("Provider event log not found for this institution.")
        result = replay_provider_event_log(log=log, actor=request.user)
        log.refresh_from_db()
        record("document.direct_upload_provider_event_replayed", tenant=tenant, actor=request.user, request=request, after={"event_log_id": str(log.id), "status": log.status, "result": result})
        return Response({"result": result, "event": DirectUploadProviderEventLogSerializer(log, context={"request": request}).data})


class MediaAuditDeliveryView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private", "POST": "documents.view_private"}

    def get(self, request):
        tenant = get_current_tenant(request)
        limit = _safe_limit(request.query_params.get("limit"), default=50, maximum=500)
        return Response(media_audit_delivery_list_payload(tenant=tenant, limit=limit))

    def post(self, request):
        tenant = get_current_tenant(request)
        data = request.data if isinstance(request.data, dict) else {}
        days = _safe_limit(data.get("days") or data.get("period_days"), default=30, maximum=365)
        recipient_email = str(data.get("recipient_email") or "").strip()
        dry_run = _parse_bool(data.get("dry_run"), default=False)
        delivery = deliver_media_audit_report(tenant=tenant, period_days=days, recipient_email=recipient_email, dry_run=dry_run, actor=request.user)
        record("document.media_audit_report_delivery", tenant=tenant, actor=request.user, request=request, after={"delivery_id": str(delivery.id), "status": delivery.status, "dry_run": dry_run})
        return Response(MediaAuditReportDeliverySerializer(delivery, context={"request": request}).data)


class MediaGovernanceSLAView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private"}

    def get(self, request):
        tenant = get_current_tenant(request)
        days = _safe_limit(request.query_params.get("days"), default=30, maximum=365)
        payload = media_governance_sla_payload(tenant=tenant, days=days)
        if (request.query_params.get("format") or "").lower() == "csv":
            return media_governance_sla_csv_response(payload)
        return Response(payload)


class P7MediaCloseoutView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private"}

    def get(self, request):
        tenant = get_current_tenant(request)
        days = _safe_limit(request.query_params.get("days"), default=30, maximum=365)
        payload = p7_closeout_payload(tenant=tenant, days=days)
        if (request.query_params.get("format") or "").lower() == "csv":
            return p7_closeout_csv_response(payload)
        return Response(payload)


class StorageLifecyclePolicyView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private", "POST": "documents.archive"}

    def get(self, request):
        return Response(storage_lifecycle_policy_payload())

    def post(self, request):
        force = _parse_bool(request.data.get("force") if isinstance(request.data, dict) else None, default=False)
        result = apply_storage_lifecycle_policy(force=force, actor=request.user)
        tenant = get_current_tenant(request)
        record("document.storage_lifecycle_policy", tenant=tenant, actor=request.user, request=request, after=result)
        return Response(result)


class MediaBillingEventView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "documents.view_private", "POST": "documents.upload"}

    def get(self, request):
        tenant = get_current_tenant(request)
        status_filter = (request.query_params.get("status") or "").strip()
        queryset = media_billing_queryset(tenant=tenant, status=status_filter)
        limit = _safe_limit(request.query_params.get("limit"), default=120, maximum=1000)
        rows = list(queryset[:limit])
        if (request.query_params.get("format") or "").lower() == "csv":
            return media_billing_csv_response(rows)
        return Response({
            "policy": billing_policy_payload(),
            "results": MediaBillingEventSerializer(rows, many=True, context={"request": request}).data,
        })

    def post(self, request):
        tenant = get_current_tenant(request)
        action = (request.data.get("action") if isinstance(request.data, dict) else "") or "emit"
        if action == "snapshot":
            result = create_storage_snapshot_events(tenant=tenant)
        elif action == "emit":
            limit = _safe_limit(request.data.get("limit") if isinstance(request.data, dict) else None, default=100, maximum=1000)
            result = emit_media_billing_events(tenant=tenant, limit=limit)
        else:
            raise ValidationError({"action": "Use snapshot or emit."})
        record("document.media_billing", tenant=tenant, actor=request.user, request=request, after=result)
        return Response(result)


class DirectUploadPublicScanWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, pk):
        expected_token = getattr(settings, "MEDIA_SCAN_CALLBACK_SHARED_SECRET", "")
        if not expected_token:
            raise PermissionDenied("Direct-upload scan webhooks require MEDIA_SCAN_CALLBACK_SHARED_SECRET.")
        provided = request.headers.get("X-Media-Scan-Token") or request.query_params.get("token")
        if provided != expected_token:
            raise PermissionDenied("Invalid media scan callback token.")
        session = DirectUploadSession.objects.select_related("tenant", "asset", "requested_by").filter(pk=pk).first()
        if session is None:
            raise NotFound("Direct-upload session not found.")
        session = record_direct_upload_scan_callback(
            session,
            status=str(request.data.get("scan_status") or request.data.get("status") or ""),
            engine=str(request.data.get("engine") or request.data.get("scanner") or ""),
            reference=str(request.data.get("reference") or request.data.get("scan_id") or request.data.get("id") or ""),
            metadata=request.data.get("metadata") if isinstance(request.data.get("metadata"), dict) else {"raw": request.data if isinstance(request.data, dict) else {}},
        )
        if session.asset_id:
            create_lifecycle_event(
                session.asset,
                DocumentLifecycleEvent.EventType.SCAN_WEBHOOK_RECEIVED,
                after={"session_id": str(session.id), "scan_status": session.scan_status, "engine": session.scan_engine, "reference": session.scan_reference},
                note="Direct-upload scanner webhook received.",
            )
        return Response({"status": "recorded", "session": DirectUploadSessionSerializer(session, context={"request": request}).data})


def _tenant_assets(tenant):
    return (
        FileAsset.objects.filter(tenant=tenant)
        .select_related("uploaded_by", "document_owner", "category")
        .annotate(disclosure_attachment_count=Count("disclosure_documents", distinct=True))
        .order_by("-created_at")
    )


def _scoped_tenant_assets(request, tenant):
    return filter_file_assets_for_subadmin(request.user, tenant, _tenant_assets(tenant))


def _safe_limit(value, *, default, maximum):
    try:
        limit = int(value or default)
    except (TypeError, ValueError):
        return default
    return max(1, min(limit, maximum))



def _merge_preserved_metadata(current, incoming):
    current = current if isinstance(current, dict) else {}
    incoming = dict(incoming or {})
    for key in ["security_scan", "upload_policy", "asset_type", "alt_text_required"]:
        if key in current and key not in incoming:
            incoming[key] = current[key]
    return incoming

def _parse_bool(value, *, default=False):
    if value in (None, ""):
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _parse_metadata(value):
    if value in (None, ""):
        return {}
    if isinstance(value, dict):
        return value
    import json

    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        raise ValidationError({"metadata": "Metadata must be a JSON object."})
    if not isinstance(parsed, dict):
        raise ValidationError({"metadata": "Metadata must be a JSON object."})
    return parsed


def _parse_category(value, tenant):
    if value in (None, ""):
        return None
    queryset = DocumentCategory.objects.filter(tenant=tenant)
    category = queryset.filter(key=value).first()
    if category is None and _looks_uuid(value):
        category = queryset.filter(id=value).first()
    if category is None:
        raise ValidationError({"category": "Category not found for this institution."})
    return category


def _parse_owner(value, tenant):
    if value in (None, ""):
        return None
    from apps.accounts.models import TenantUserMembership, User

    user = User.objects.filter(id=value).first() if _looks_uuid(value) else User.objects.filter(email=value).first()
    if user is None:
        raise ValidationError({"document_owner": "User not found."})
    if not TenantUserMembership.objects.filter(tenant=tenant, user=user, status=TenantUserMembership.Status.ACTIVE).exists():
        raise ValidationError({"document_owner": "Document owner must be an active user of this institution."})
    return user


def _parse_datetime(value):
    if value in (None, ""):
        return None
    from django.utils.dateparse import parse_datetime

    parsed = parse_datetime(str(value))
    if parsed is None:
        raise ValidationError({"expires_at": "Use an ISO-8601 datetime."})
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def _lifecycle_events_csv(rows):
    import csv
    from io import StringIO

    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["created_at", "event_type", "asset_id", "asset_filename", "actor_email", "note"])
    for row in rows:
        writer.writerow([
            row.created_at.isoformat() if row.created_at else "",
            row.event_type,
            str(row.asset_id),
            getattr(row.asset, "original_filename", ""),
            getattr(row.actor, "email", ""),
            row.note,
        ])
    response = HttpResponse(buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="document-lifecycle-events.csv"'
    return response


def _looks_uuid(value):
    from uuid import UUID

    try:
        UUID(str(value))
        return True
    except (TypeError, ValueError):
        return False


def _check_visibility_change(user, tenant, visibility):
    if visibility == FileAsset.Visibility.PUBLIC and not user_has_permission(
        user, tenant, "documents.publish"
    ):
        raise PermissionDenied("You do not have permission to make documents public.")
    if visibility in (FileAsset.Visibility.TENANT_PRIVATE, FileAsset.Visibility.RESTRICTED):
        # Uploaders may keep documents private/restricted. Archiving or deleting
        # the asset itself remains protected by documents.archive.
        return
    if visibility not in {choice for choice, _ in FileAsset.Visibility.choices}:
        raise ValidationError({"visibility": "Invalid document visibility."})


def _check_restricted_download_access(user, tenant, asset):
    if asset.visibility != FileAsset.Visibility.RESTRICTED:
        return
    if asset.document_owner_id and asset.document_owner_id == getattr(user, "id", None):
        return
    if asset.uploaded_by_id and asset.uploaded_by_id == getattr(user, "id", None):
        return
    if user_has_permission(user, tenant, "documents.view_restricted"):
        return
    if has_active_restricted_access_grant(asset=asset, user=user):
        return
    raise PermissionDenied("You do not have permission to download restricted documents.")


def _ensure_not_attached(asset):
    if asset.disclosure_documents.exists():
        raise ValidationError("This document is attached to a UGC disclosure and cannot be deleted.")

    # These relations use related_name='+' by design, so check them explicitly.
    from apps.academics.models import AcademicCalendar
    from apps.people.models import PeopleProfile
    from apps.public_site.models import GalleryImage, Notice
    from apps.tenants.models import TenantTheme

    checks = [
        (AcademicCalendar.objects.filter(file_asset=asset).exists(), "academic calendar"),
        (PeopleProfile.objects.filter(photo_file=asset).exists(), "people profile"),
        (Notice.objects.filter(file_asset=asset).exists(), "notice"),
        (GalleryImage.objects.filter(file_asset=asset).exists(), "gallery image"),
        (TenantTheme.objects.filter(Q(logo_file=asset) | Q(favicon_file=asset)).exists(), "tenant theme"),
    ]
    for attached, label in checks:
        if attached:
            raise ValidationError(f"This document is attached to a {label} record and cannot be deleted.")
