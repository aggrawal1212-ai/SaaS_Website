from django.conf import settings
from rest_framework import serializers

from .lifecycle import asset_governance_payload
from .models import CDNInvalidationRequest, DirectUploadProviderEventLog, DocumentCategory, DirectUploadSession, DocumentLifecycleEvent, FileAsset, FileAssetVersion, MediaAuditReportDelivery, MediaBillingEvent, MediaJob, RestrictedDocumentAccessGrant, TenantMediaQuota


class DocumentCategorySerializer(serializers.ModelSerializer):
    asset_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = DocumentCategory
        fields = [
            "id", "key", "name", "description", "audience", "public_by_default",
            "sequence", "is_active", "asset_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "asset_count", "created_at", "updated_at"]


class FileAssetVersionSerializer(serializers.ModelSerializer):
    replaced_by_email = serializers.CharField(source="replaced_by.email", read_only=True, allow_null=True)
    replaced_by_name = serializers.CharField(source="replaced_by.full_name", read_only=True, allow_null=True)

    class Meta:
        model = FileAssetVersion
        fields = [
            "id", "version_number", "original_filename", "mime_type", "size_bytes",
            "storage_backend", "storage_path", "checksum", "metadata", "change_reason",
            "preserved_public_url", "uploaded_by", "replaced_by_email", "replaced_by_name",
            "created_at",
        ]
        read_only_fields = fields


class DocumentLifecycleEventSerializer(serializers.ModelSerializer):
    actor_email = serializers.CharField(source="actor.email", read_only=True, allow_null=True)
    actor_name = serializers.CharField(source="actor.full_name", read_only=True, allow_null=True)

    class Meta:
        model = DocumentLifecycleEvent
        fields = [
            "id", "event_type", "actor_email", "actor_name", "before_data",
            "after_data", "note", "created_at",
        ]
        read_only_fields = fields


class FileAssetSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    local_admin_url = serializers.SerializerMethodField()
    uploaded_by_email = serializers.CharField(source="uploaded_by.email", read_only=True, allow_null=True)
    uploaded_by_name = serializers.CharField(source="uploaded_by.full_name", read_only=True, allow_null=True)
    document_owner_email = serializers.CharField(source="document_owner.email", read_only=True, allow_null=True)
    document_owner_name = serializers.CharField(source="document_owner.full_name", read_only=True, allow_null=True)
    category_key = serializers.CharField(source="category.key", read_only=True, allow_null=True)
    category_name = serializers.CharField(source="category.name", read_only=True, allow_null=True)
    disclosure_attachment_count = serializers.SerializerMethodField()
    media = serializers.SerializerMethodField()
    governance = serializers.SerializerMethodField()
    version_history = serializers.SerializerMethodField()
    lifecycle_events = serializers.SerializerMethodField()

    class Meta:
        model = FileAsset
        fields = [
            "id", "original_filename", "mime_type", "size_bytes",
            "category", "category_key", "category_name", "visibility", "lifecycle_status",
            "document_owner", "document_owner_email", "document_owner_name",
            "review_due_at", "expires_at", "archived_at", "archive_retention_until", "physical_deleted_at",
            "version_number", "is_current_version",
            "public_download_count", "last_public_downloaded_at", "replaced_by", "storage_backend", "storage_path", "url", "local_admin_url",
            "checksum", "metadata", "media", "governance", "version_history",
            "lifecycle_events", "uploaded_by_email", "uploaded_by_name",
            "disclosure_attachment_count", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "original_filename", "mime_type", "size_bytes", "storage_backend",
            "storage_path", "url", "local_admin_url", "checksum", "uploaded_by_email",
            "category_key", "category_name", "document_owner_email", "document_owner_name",
            "archived_at", "archive_retention_until", "physical_deleted_at",
            "version_number", "is_current_version", "public_download_count", "last_public_downloaded_at", "replaced_by", "uploaded_by_name",
            "disclosure_attachment_count", "version_history", "lifecycle_events",
            "created_at", "updated_at",
        ]

    def _absolute_media_url(self, path):
        if not path:
            return None
        request = self.context.get("request")
        from .storage_urls import public_delivery_url_for_path
        url = public_delivery_url_for_path(path) or settings.MEDIA_URL + path
        return request.build_absolute_uri(url) if request is not None and url.startswith("/") else url

    def get_url(self, obj):
        if obj.visibility == FileAsset.Visibility.PUBLIC:
            return self._absolute_media_url(obj.storage_path)
        return None

    def get_local_admin_url(self, obj):
        if settings.DEBUG:
            return self._absolute_media_url(obj.storage_path)
        return None

    def get_disclosure_attachment_count(self, obj):
        annotated = getattr(obj, "disclosure_attachment_count", None)
        if annotated is not None:
            return annotated
        return obj.disclosure_documents.count() if obj.pk else 0

    def get_media(self, obj):
        from .media_manager import media_asset_extra

        return media_asset_extra(obj)

    def get_governance(self, obj):
        return asset_governance_payload(obj)

    def get_version_history(self, obj):
        versions = obj.versions.select_related("replaced_by").all()[:10] if obj.pk else []
        return FileAssetVersionSerializer(versions, many=True, context=self.context).data

    def get_lifecycle_events(self, obj):
        events = obj.lifecycle_events.select_related("actor").all()[:10] if obj.pk else []
        return DocumentLifecycleEventSerializer(events, many=True, context=self.context).data


class PublicFileAssetSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    category_key = serializers.CharField(source="category.key", read_only=True, allow_null=True)
    category_name = serializers.CharField(source="category.name", read_only=True, allow_null=True)
    title = serializers.SerializerMethodField()
    file_type = serializers.SerializerMethodField()
    media = serializers.SerializerMethodField()
    governance = serializers.SerializerMethodField()
    metadata = serializers.SerializerMethodField()
    public_download_url = serializers.SerializerMethodField()

    class Meta:
        model = FileAsset
        fields = [
            "id", "title", "original_filename", "mime_type", "file_type", "size_bytes",
            "category_key", "category_name", "url", "metadata", "media", "governance",
            "lifecycle_status", "review_due_at", "expires_at", "version_number",
            "public_download_count", "last_public_downloaded_at", "public_download_url",
            "created_at", "updated_at",
        ]
        read_only_fields = fields

    def _absolute_media_url(self, path):
        if not path:
            return None
        request = self.context.get("request")
        from .storage_urls import public_delivery_url_for_path
        url = public_delivery_url_for_path(path) or settings.MEDIA_URL + path
        return request.build_absolute_uri(url) if request is not None and url.startswith("/") else url

    def get_url(self, obj):
        if obj.visibility == FileAsset.Visibility.PUBLIC:
            return self._absolute_media_url(obj.storage_path)
        return None


    def get_public_download_url(self, obj):
        if obj.visibility != FileAsset.Visibility.PUBLIC:
            return None
        request = self.context.get("request")
        tenant_slug = getattr(getattr(obj, "tenant", None), "slug", None)
        if not tenant_slug:
            return None
        path = f"/api/v1/public/{tenant_slug}/documents/{obj.id}/download/"
        return request.build_absolute_uri(path) if request is not None else path

    def get_title(self, obj):
        metadata = obj.metadata if isinstance(obj.metadata, dict) else {}
        return metadata.get("title") or obj.original_filename

    def get_file_type(self, obj):
        mime = (obj.mime_type or "").lower()
        if mime.startswith("image/"):
            return "image"
        if mime == "application/pdf":
            return "pdf"
        if "spreadsheet" in mime or mime in {"text/csv", "application/vnd.ms-excel"}:
            return "spreadsheet"
        if "wordprocessing" in mime or mime == "application/msword":
            return "document"
        return "file"

    def get_metadata(self, obj):
        metadata = obj.metadata if isinstance(obj.metadata, dict) else {}
        public_keys = {"title", "public_label", "alt_text", "caption", "tags", "asset_type", "academic_year", "programme", "category", "image", "responsive"}
        return {key: value for key, value in metadata.items() if key in public_keys}

    def get_media(self, obj):
        from .media_manager import media_asset_extra

        media = media_asset_extra(obj)
        return {
            "asset_type": media.get("asset_type"),
            "asset_type_label": media.get("asset_type_label"),
            "asset_group": media.get("asset_group"),
            "is_image": media.get("is_image"),
            "title": media.get("title"),
            "alt_text": media.get("alt_text"),
            "caption": media.get("caption"),
            "tags": media.get("tags"),
            "image": media.get("image"),
            "responsive": media.get("responsive"),
        }

    def get_governance(self, obj):
        payload = asset_governance_payload(obj)
        return {
            "is_publicly_accessible": payload["is_publicly_accessible"],
            "public_url_status": payload["public_url_status"],
            "is_image": payload["is_image"],
            "alt_text_required": payload["alt_text_required"],
            "has_required_alt_text": payload["has_required_alt_text"],
            "lifecycle_status": payload["lifecycle_status"],
            "review_status": payload["review_status"],
            "review_due_at": payload["review_due_at"],
            "expires_at": payload["expires_at"],
            "document_owner": payload["document_owner"],
            "version_number": payload["version_number"],
            "public_download_count": payload.get("public_download_count"),
            "last_public_downloaded_at": payload.get("last_public_downloaded_at"),
            "image_dimensions_status": payload.get("image_dimensions_status"),
            "derivative_status": payload.get("derivative_status"),
        }


class MediaJobSerializer(serializers.ModelSerializer):
    asset_filename = serializers.CharField(source="asset.original_filename", read_only=True, allow_null=True)
    created_by_email = serializers.CharField(source="created_by.email", read_only=True, allow_null=True)
    tenant_slug = serializers.CharField(source="tenant.slug", read_only=True, allow_null=True)
    can_retry = serializers.SerializerMethodField()

    class Meta:
        model = MediaJob
        fields = [
            "id", "tenant", "tenant_slug", "asset", "asset_filename", "job_type",
            "status", "priority", "attempts", "max_attempts", "scheduled_at",
            "started_at", "finished_at", "created_by", "created_by_email",
            "last_error", "payload", "result", "can_retry", "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_can_retry(self, obj):
        return obj.status == MediaJob.Status.FAILED and obj.attempts < obj.max_attempts


class DirectUploadSessionSerializer(serializers.ModelSerializer):
    requested_by_email = serializers.CharField(source="requested_by.email", read_only=True, allow_null=True)
    asset_filename = serializers.CharField(source="asset.original_filename", read_only=True, allow_null=True)
    category_key = serializers.CharField(source="category.key", read_only=True, allow_null=True)
    category_name = serializers.CharField(source="category.name", read_only=True, allow_null=True)

    class Meta:
        model = DirectUploadSession
        fields = [
            "id", "tenant", "asset", "asset_filename", "requested_by", "requested_by_email",
            "provider", "status", "original_filename", "mime_type", "size_bytes",
            "visibility", "category", "category_key", "category_name", "storage_path",
            "upload_url", "upload_fields", "metadata", "policy", "expires_at",
            "completed_at", "object_verified_at", "object_size_bytes", "object_checksum",
            "scan_status", "scan_engine", "scan_reference", "scan_completed_at",
            "provider_event_reference", "provider_event_payload", "provider_event_completed_at",
            "error_message", "created_at", "updated_at",
        ]
        read_only_fields = fields


class FileAssetUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = FileAsset
        fields = [
            "category", "visibility", "metadata", "document_owner",
            "review_due_at", "expires_at", "lifecycle_status",
        ]

    def validate_metadata(self, value):
        if value is None:
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError("Document metadata must be a JSON object.")
        return value


    def validate_category(self, category):
        request = self.context.get("request")
        from apps.tenants.middleware import get_current_tenant

        tenant = get_current_tenant(request) if request is not None else None
        if category is not None and tenant is not None and category.tenant_id != tenant.id:
            raise serializers.ValidationError("Category not found for this institution.")
        return category

    def validate_document_owner(self, owner):
        if owner is None:
            return None
        request = self.context.get("request")
        from apps.accounts.models import TenantUserMembership
        from apps.tenants.middleware import get_current_tenant

        tenant = get_current_tenant(request) if request is not None else None
        if tenant is not None and not TenantUserMembership.objects.filter(
            tenant=tenant,
            user=owner,
            status=TenantUserMembership.Status.ACTIVE,
        ).exists():
            raise serializers.ValidationError("Document owner must be an active user of this institution.")
        return owner

    def validate_lifecycle_status(self, value):
        if value == FileAsset.LifecycleStatus.REPLACED:
            raise serializers.ValidationError("Use the replace-file workflow instead of setting replaced manually.")
        return value

    def validate(self, attrs):
        review_due_at = attrs.get("review_due_at", getattr(self.instance, "review_due_at", None))
        expires_at = attrs.get("expires_at", getattr(self.instance, "expires_at", None))
        if review_due_at and expires_at and review_due_at > expires_at:
            raise serializers.ValidationError({"review_due_at": "Review date cannot be after expiry date."})
        return attrs


class TenantMediaQuotaSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantMediaQuota
        fields = [
            "id", "tenant", "max_storage_bytes", "max_file_count",
            "max_public_storage_bytes", "max_private_storage_bytes",
            "max_bytes_by_category", "warning_threshold_percent",
            "is_enforced", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "tenant", "created_at", "updated_at"]


class CDNInvalidationRequestSerializer(serializers.ModelSerializer):
    asset_filename = serializers.CharField(source="asset.original_filename", read_only=True, allow_null=True)
    requested_by_email = serializers.CharField(source="requested_by.email", read_only=True, allow_null=True)

    class Meta:
        model = CDNInvalidationRequest
        fields = [
            "id", "tenant", "asset", "asset_filename", "requested_by",
            "requested_by_email", "provider", "status", "paths", "reason",
            "result", "execution_mode", "provider_reference", "sent_at", "completed_at", "error_message", "created_at", "updated_at",
        ]
        read_only_fields = fields


class RestrictedDocumentAccessGrantSerializer(serializers.ModelSerializer):
    asset_filename = serializers.CharField(source="asset.original_filename", read_only=True, allow_null=True)
    requested_by_email = serializers.CharField(source="requested_by.email", read_only=True, allow_null=True)
    requested_by_name = serializers.CharField(source="requested_by.full_name", read_only=True, allow_null=True)
    reviewed_by_email = serializers.CharField(source="reviewed_by.email", read_only=True, allow_null=True)
    reviewed_by_name = serializers.CharField(source="reviewed_by.full_name", read_only=True, allow_null=True)

    class Meta:
        model = RestrictedDocumentAccessGrant
        fields = [
            "id", "tenant", "asset", "asset_filename", "requested_by",
            "requested_by_email", "requested_by_name", "reviewed_by",
            "reviewed_by_email", "reviewed_by_name", "status", "reason",
            "review_note", "notification_status", "notification_sent_at", "notification_error", "expires_at", "reviewed_at", "created_at", "updated_at",
        ]
        read_only_fields = fields


class MediaBillingEventSerializer(serializers.ModelSerializer):
    tenant_slug = serializers.CharField(source="tenant.slug", read_only=True, allow_null=True)
    asset_filename = serializers.CharField(source="asset.original_filename", read_only=True, allow_null=True)

    class Meta:
        model = MediaBillingEvent
        fields = [
            "id", "tenant", "tenant_slug", "asset", "asset_filename", "event_type",
            "status", "quantity", "unit", "idempotency_key", "external_reference",
            "metadata", "emitted_at", "error_message", "created_at", "updated_at",
        ]
        read_only_fields = fields


class DirectUploadProviderEventLogSerializer(serializers.ModelSerializer):
    tenant_slug = serializers.CharField(source="tenant.slug", read_only=True, allow_null=True)
    session_filename = serializers.CharField(source="session.original_filename", read_only=True, allow_null=True)
    asset_filename = serializers.CharField(source="asset.original_filename", read_only=True, allow_null=True)
    last_replayed_by_email = serializers.CharField(source="last_replayed_by.email", read_only=True, allow_null=True)

    class Meta:
        model = DirectUploadProviderEventLog
        fields = [
            "id", "tenant", "tenant_slug", "session", "session_filename", "asset",
            "asset_filename", "provider", "shape", "event_reference", "storage_path",
            "status", "signature_status", "signature_detail", "payload", "result",
            "error_message", "replay_count", "last_replayed_at", "last_replayed_by",
            "last_replayed_by_email", "created_at", "updated_at",
        ]
        read_only_fields = fields


class MediaAuditReportDeliverySerializer(serializers.ModelSerializer):
    tenant_slug = serializers.CharField(source="tenant.slug", read_only=True, allow_null=True)
    requested_by_email = serializers.CharField(source="requested_by.email", read_only=True, allow_null=True)

    class Meta:
        model = MediaAuditReportDelivery
        fields = [
            "id", "tenant", "tenant_slug", "requested_by", "requested_by_email",
            "period_days", "recipient_email", "status", "dry_run", "report_summary",
            "delivery_metadata", "sent_at", "error_message", "created_at", "updated_at",
        ]
        read_only_fields = fields
