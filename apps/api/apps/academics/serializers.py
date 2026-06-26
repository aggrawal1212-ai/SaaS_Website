from rest_framework import serializers

from apps.tenants.middleware import get_current_tenant

from django.template.defaultfilters import slugify

from .import_lifecycle import import_batch_detail_payload, import_batch_summary_payload
from .models import AcademicCalendar, Department, FeeStructure, MasterDataColumn, MasterDataImportBatch, Program


def _request_tenant(serializer):
    request = serializer.context.get("request")
    return get_current_tenant(request) if request is not None else None


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "name", "slug", "code", "description", "extra_data", "status", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class ProgramSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = Program
        fields = [
            "id", "department", "department_name", "name", "code", "level",
            "duration_text", "mode", "status", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "department_name", "created_at", "updated_at"]

    def validate_department(self, department):
        tenant = _request_tenant(self)
        if department is not None and tenant is not None and department.tenant_id != tenant.id:
            raise serializers.ValidationError("Selected department does not belong to the current tenant.")
        return department


class AcademicCalendarSerializer(serializers.ModelSerializer):
    file_name = serializers.CharField(source="file_asset.original_filename", read_only=True)

    class Meta:
        model = AcademicCalendar
        fields = ["id", "academic_year", "title", "notes", "file_asset", "file_name", "created_at", "updated_at"]
        read_only_fields = ["id", "file_name", "created_at", "updated_at"]

    def validate_file_asset(self, file_asset):
        tenant = _request_tenant(self)
        if file_asset is not None and tenant is not None and file_asset.tenant_id not in (tenant.id, None):
            raise serializers.ValidationError("Selected file does not belong to the current tenant.")
        return file_asset


class FeeStructureSerializer(serializers.ModelSerializer):
    program_name = serializers.CharField(source="program.name", read_only=True)
    program_code = serializers.CharField(source="program.code", read_only=True)

    class Meta:
        model = FeeStructure
        fields = [
            "id", "program", "program_name", "program_code", "academic_year", "components",
            "total_amount_inr", "notes", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "program_name", "program_code", "created_at", "updated_at"]

    def validate_program(self, program):
        tenant = _request_tenant(self)
        if tenant is not None and program.tenant_id != tenant.id:
            raise serializers.ValidationError("Selected program does not belong to the current tenant.")
        return program


class MasterDataColumnSerializer(serializers.ModelSerializer):
    class Meta:
        model = MasterDataColumn
        fields = [
            "id", "column_key", "label", "canonical_field", "target_entity", "data_type",
            "is_required", "is_system", "is_active", "sequence", "help_text", "sample_value",
            "aliases", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "is_system", "created_at", "updated_at"]
        extra_kwargs = {"column_key": {"required": False, "allow_blank": True}}

    def validate(self, attrs):
        instance = self.instance
        label = attrs.get("label", getattr(instance, "label", ""))
        column_key = attrs.get("column_key", getattr(instance, "column_key", ""))
        if not column_key and label:
            attrs["column_key"] = slugify(label)[:96]
        aliases = attrs.get("aliases", getattr(instance, "aliases", []))
        if aliases is None:
            attrs["aliases"] = []
        elif not isinstance(aliases, list):
            raise serializers.ValidationError({"aliases": "Aliases must be a list of header names."})
        return attrs

    def validate_label(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Column label is required.")
        return value

    def validate_column_key(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Column key is required.")
        return value


class MasterDataImportBatchSerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(source="actor.email", read_only=True)
    summary = serializers.SerializerMethodField()
    issues_by_sheet = serializers.SerializerMethodField()
    mutation_log = serializers.SerializerMethodField()
    rollback = serializers.SerializerMethodField()

    class Meta:
        model = MasterDataImportBatch
        fields = [
            "id", "source_format", "original_filename", "mode", "status", "dry_run",
            "generate_pages", "publish_pages", "update_existing", "rows_seen", "rows_ready",
            "rows_imported", "departments_created", "departments_updated", "people_created",
            "people_updated", "pages_created", "pages_updated", "columns_seen",
            "validation_errors", "skipped_rows", "warnings", "preview_rows", "report",
            "summary", "issues_by_sheet", "mutation_log", "rollback",
            "actor_email", "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_summary(self, obj):
        return import_batch_summary_payload(obj)

    def get_issues_by_sheet(self, obj):
        return import_batch_detail_payload(obj)["issues_by_sheet"]

    def get_mutation_log(self, obj):
        return import_batch_detail_payload(obj)["mutation_log"]

    def get_rollback(self, obj):
        return import_batch_detail_payload(obj)["rollback"]
