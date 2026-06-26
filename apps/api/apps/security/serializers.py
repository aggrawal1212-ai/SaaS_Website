from rest_framework import serializers

from .models import CspViolationReport, DataSubjectRequest, DependencyScanRun, PrivacyPurposeRecord, SecurityControlAssessment, SecurityIncident


class SecurityControlAssessmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = SecurityControlAssessment
        fields = [
            "id", "tenant", "scope", "control_key", "category", "title", "description", "asvs_reference",
            "severity", "status", "evidence", "owner", "remediation_notes", "due_at", "last_reviewed_at", "updated_at",
        ]
        read_only_fields = ["id", "tenant", "scope", "control_key", "category", "title", "description", "asvs_reference", "last_reviewed_at", "updated_at"]


class PrivacyPurposeRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = PrivacyPurposeRecord
        fields = [
            "id", "key", "name", "purpose", "data_categories", "data_subjects", "legal_basis", "retention_days",
            "systems", "third_parties", "cross_border_transfer", "public_notice_required", "status", "owner",
            "last_reviewed_at", "updated_at",
        ]
        read_only_fields = ["id", "last_reviewed_at", "updated_at"]


class DataSubjectRequestSerializer(serializers.ModelSerializer):
    requester_email = serializers.EmailField(write_only=True, required=False)

    class Meta:
        model = DataSubjectRequest
        fields = [
            "id", "request_type", "status", "requester_email", "requester_email_hash", "requester_email_normalized",
            "summary", "verification_notes", "response_notes", "due_at", "completed_at", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "requester_email_hash", "requester_email_normalized", "due_at", "completed_at", "created_at", "updated_at"]


class SecurityIncidentSerializer(serializers.ModelSerializer):
    class Meta:
        model = SecurityIncident
        fields = [
            "id", "tenant", "incident_type", "severity", "status", "title", "summary", "impact",
            "containment_notes", "root_cause", "breach_notification_required", "detected_at", "resolved_at",
            "metadata", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "tenant", "detected_at", "resolved_at", "created_at", "updated_at"]


class CspViolationReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = CspViolationReport
        fields = [
            "id", "tenant", "status", "disposition", "effective_directive", "violated_directive",
            "blocked_uri", "document_uri", "referrer", "source_file", "line_number", "column_number",
            "sample", "reviewed_at", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "tenant", "disposition", "effective_directive", "violated_directive",
            "blocked_uri", "document_uri", "referrer", "source_file", "line_number", "column_number",
            "sample", "reviewed_at", "created_at", "updated_at",
        ]


class DependencyScanRunSerializer(serializers.ModelSerializer):
    class Meta:
        model = DependencyScanRun
        fields = [
            "id", "scan_type", "status", "tool", "command", "manifest_paths", "findings",
            "stdout_summary", "stderr_summary", "exit_code", "started_at", "completed_at", "created_at", "updated_at",
        ]
        read_only_fields = fields
