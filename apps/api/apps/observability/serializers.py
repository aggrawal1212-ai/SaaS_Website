from rest_framework import serializers

from .models import AlertEvent, BackgroundJobMetric, ErrorEvent, PublicAnalyticsEvent, RequestMetric, SupportAccessGrant, SupportNote


class RequestMetricSerializer(serializers.ModelSerializer):
    tenant_slug = serializers.CharField(source="tenant.slug", read_only=True)
    actor_email = serializers.EmailField(source="actor_user.email", read_only=True)

    class Meta:
        model = RequestMetric
        fields = [
            "id",
            "tenant_slug",
            "actor_email",
            "request_id",
            "method",
            "path",
            "host",
            "status_code",
            "duration_ms",
            "is_error",
            "created_at",
        ]


class ErrorEventSerializer(serializers.ModelSerializer):
    tenant_slug = serializers.CharField(source="tenant.slug", read_only=True)
    actor_email = serializers.EmailField(source="actor_user.email", read_only=True)
    resolved_by_email = serializers.EmailField(source="resolved_by.email", read_only=True)

    class Meta:
        model = ErrorEvent
        fields = [
            "id",
            "tenant_slug",
            "actor_email",
            "source",
            "severity",
            "status",
            "request_id",
            "method",
            "path",
            "status_code",
            "exception_class",
            "message",
            "fingerprint",
            "traceback_hash",
            "context",
            "first_seen_at",
            "last_seen_at",
            "occurrence_count",
            "resolved_at",
            "resolved_by_email",
            "created_at",
        ]


class BackgroundJobMetricSerializer(serializers.ModelSerializer):
    tenant_slug = serializers.CharField(source="tenant.slug", read_only=True)

    class Meta:
        model = BackgroundJobMetric
        fields = [
            "id",
            "tenant_slug",
            "task_id",
            "task_name",
            "queue",
            "status",
            "duration_ms",
            "started_at",
            "finished_at",
            "error_class",
            "error_message",
            "context",
            "created_at",
        ]


class AlertEventSerializer(serializers.ModelSerializer):
    tenant_slug = serializers.CharField(source="tenant.slug", read_only=True)
    acknowledged_by_email = serializers.EmailField(source="acknowledged_by.email", read_only=True)
    resolved_by_email = serializers.EmailField(source="resolved_by.email", read_only=True)

    class Meta:
        model = AlertEvent
        fields = [
            "id",
            "tenant_slug",
            "alert_type",
            "severity",
            "status",
            "source",
            "object_key",
            "title",
            "message",
            "context",
            "triggered_at",
            "acknowledged_at",
            "acknowledged_by_email",
            "resolved_at",
            "resolved_by_email",
            "created_at",
        ]

class PublicAnalyticsEventSerializer(serializers.ModelSerializer):
    tenant_slug = serializers.CharField(source="tenant.slug", read_only=True)

    class Meta:
        model = PublicAnalyticsEvent
        fields = [
            "id",
            "tenant_slug",
            "event_type",
            "path",
            "host",
            "canonical_url",
            "source_type",
            "source_id",
            "source_slug",
            "title",
            "search_query",
            "search_source_type",
            "result_count",
            "metadata",
            "occurred_at",
            "created_at",
        ]

class SupportNoteSerializer(serializers.ModelSerializer):
    tenant_slug = serializers.CharField(source="tenant.slug", read_only=True)
    author_email = serializers.EmailField(source="author_user.email", read_only=True)
    author_name = serializers.CharField(source="author_user.full_name", read_only=True)

    class Meta:
        model = SupportNote
        fields = [
            "id",
            "tenant_slug",
            "author_email",
            "author_name",
            "note_type",
            "priority",
            "status",
            "title",
            "body",
            "is_pinned",
            "follow_up_at",
            "closed_at",
            "metadata",
            "created_at",
            "updated_at",
        ]


class SupportAccessGrantSerializer(serializers.ModelSerializer):
    tenant_slug = serializers.CharField(source="tenant.slug", read_only=True)
    requested_by_email = serializers.EmailField(source="requested_by.email", read_only=True)
    approved_by_email = serializers.EmailField(source="approved_by.email", read_only=True)
    revoked_by_email = serializers.EmailField(source="revoked_by.email", read_only=True)
    is_currently_active = serializers.BooleanField(read_only=True)

    class Meta:
        model = SupportAccessGrant
        fields = [
            "id",
            "tenant_slug",
            "requested_by_email",
            "approved_by_email",
            "revoked_by_email",
            "status",
            "scope",
            "reason",
            "starts_at",
            "expires_at",
            "approved_at",
            "revoked_at",
            "last_used_at",
            "is_currently_active",
            "metadata",
            "created_at",
            "updated_at",
        ]

