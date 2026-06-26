from rest_framework import serializers

from .models import (
    ComplianceFramework,
    DisclosureSection,
    TenantDisclosureDocument,
    TenantDisclosureItem,
    TenantDisclosureVersion,
)




class ComplianceFrameworkSerializer(serializers.ModelSerializer):
    sections_count = serializers.IntegerField(read_only=True)
    item_definitions_count = serializers.IntegerField(read_only=True)
    tenant_items_count = serializers.IntegerField(read_only=True)
    tenant_compliant_items_count = serializers.IntegerField(read_only=True)
    tenant_missing_items_count = serializers.IntegerField(read_only=True)
    checklist_available = serializers.SerializerMethodField()

    class Meta:
        model = ComplianceFramework
        fields = [
            "id",
            "code",
            "name",
            "short_name",
            "description",
            "framework_type",
            "authority_name",
            "source_url",
            "public_page_type_key",
            "lifecycle_status",
            "sequence",
            "is_active",
            "is_primary",
            "sections_count",
            "item_definitions_count",
            "tenant_items_count",
            "tenant_compliant_items_count",
            "tenant_missing_items_count",
            "checklist_available",
        ]

    def get_checklist_available(self, obj):
        return obj.lifecycle_status == ComplianceFramework.LifecycleStatus.CHECKLIST_ENABLED


def membership_display(membership):
    if membership is None:
        return None
    user = membership.user
    label = user.full_name or user.email
    designation = membership.designation or membership.get_membership_type_display()
    return {
        "id": str(membership.id),
        "user_id": str(user.id),
        "label": label,
        "email": user.email,
        "designation": designation,
        "membership_type": membership.membership_type,
        "status": membership.status,
    }

class SectionSerializer(serializers.ModelSerializer):
    framework_code = serializers.CharField(source="framework.code", read_only=True)
    framework_name = serializers.CharField(source="framework.name", read_only=True)

    class Meta:
        model = DisclosureSection
        fields = [
            "id",
            "framework_code",
            "framework_name",
            "code",
            "name",
            "sequence",
            "is_mandatory",
        ]


class VersionSerializer(serializers.ModelSerializer):
    documents_count = serializers.IntegerField(source="documents.count", read_only=True)

    class Meta:
        model = TenantDisclosureVersion
        fields = [
            "id", "version_number", "title", "content_body", "structured_data",
            "external_links", "status", "submitted_at", "approved_at",
            "published_at", "change_summary", "documents_count",
        ]


class ItemSerializer(serializers.ModelSerializer):
    code = serializers.CharField(source="definition.code", read_only=True)
    title = serializers.CharField(source="definition.title", read_only=True)
    section = serializers.CharField(source="definition.section.code", read_only=True)
    framework_code = serializers.CharField(source="definition.section.framework.code", read_only=True)
    allow_not_applicable = serializers.BooleanField(
        source="definition.allow_not_applicable", read_only=True
    )
    expected_content_type = serializers.CharField(
        source="definition.expected_content_type", read_only=True
    )
    current_version = VersionSerializer(read_only=True)
    has_draft = serializers.SerializerMethodField()
    has_submitted = serializers.SerializerMethodField()
    has_approved = serializers.SerializerMethodField()
    has_public_version = serializers.SerializerMethodField()
    assigned_owner = serializers.SerializerMethodField()
    assigned_reviewer = serializers.SerializerMethodField()

    class Meta:
        model = TenantDisclosureItem
        fields = [
            "id", "code", "title", "section", "framework_code", "status", "applicability_status",
            "not_applicable_reason", "allow_not_applicable", "expected_content_type",
            "current_version", "has_draft", "has_submitted", "has_approved",
            "has_public_version", "last_reviewed_at", "next_review_due_at",
            "assigned_owner", "assigned_reviewer", "owner_due_at", "review_due_at",
            "priority", "assignment_notes", "assignment_updated_at",
        ]

    def get_has_draft(self, obj):
        return obj.versions.filter(status=TenantDisclosureVersion.Status.DRAFT).exists()

    def get_has_submitted(self, obj):
        return obj.versions.filter(status=TenantDisclosureVersion.Status.SUBMITTED).exists()

    def get_has_approved(self, obj):
        return obj.versions.filter(status=TenantDisclosureVersion.Status.APPROVED).exists()

    def get_has_public_version(self, obj):
        return bool(obj.current_version_id and obj.current_version.status == TenantDisclosureVersion.Status.PUBLISHED)

    def get_assigned_owner(self, obj):
        return membership_display(obj.assigned_owner_membership)

    def get_assigned_reviewer(self, obj):
        return membership_display(obj.assigned_reviewer_membership)


class ItemDetailSerializer(ItemSerializer):
    versions = VersionSerializer(many=True, read_only=True)

    class Meta(ItemSerializer.Meta):
        fields = ItemSerializer.Meta.fields + ["versions"]


class DraftSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255, required=False, allow_blank=True)
    content_body = serializers.CharField(required=False, allow_blank=True)
    structured_data = serializers.JSONField(required=False)
    external_links = serializers.JSONField(required=False)
    change_summary = serializers.CharField(required=False, allow_blank=True)


class AssignmentSerializer(serializers.Serializer):
    assigned_owner_membership_id = serializers.UUIDField(required=False, allow_null=True)
    assigned_reviewer_membership_id = serializers.UUIDField(required=False, allow_null=True)
    owner_due_at = serializers.DateTimeField(required=False, allow_null=True)
    review_due_at = serializers.DateTimeField(required=False, allow_null=True)
    priority = serializers.ChoiceField(
        choices=TenantDisclosureItem.Priority.choices, required=False
    )
    assignment_notes = serializers.CharField(required=False, allow_blank=True)



class EvidenceLifecycleSerializer(serializers.Serializer):
    evidence_review_due_at = serializers.DateTimeField(required=False, allow_null=True)
    evidence_expires_at = serializers.DateTimeField(required=False, allow_null=True)
    replacement_status = serializers.ChoiceField(
        choices=TenantDisclosureDocument.ReplacementStatus.choices, required=False
    )
    replaced_by_document_id = serializers.UUIDField(required=False, allow_null=True)
    lifecycle_notes = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        review_due_at = attrs.get("evidence_review_due_at")
        expires_at = attrs.get("evidence_expires_at")
        if review_due_at and expires_at and review_due_at > expires_at:
            raise serializers.ValidationError(
                {"evidence_review_due_at": "Review due date cannot be after evidence expiry date."}
            )
        return attrs
