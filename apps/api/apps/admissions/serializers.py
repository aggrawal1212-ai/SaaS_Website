from rest_framework import serializers

from apps.academics.models import Program
from apps.tenants.middleware import get_current_tenant

from .models import (
    AdmissionProgramOffering,
    AdmissionSession,
    Application,
    ApplicationForm,
    ApplicationFormField,
    FeeHead,
)


class TenantScopedRelationMixin:
    """Reject cross-tenant foreign keys at serializer level.

    Tenant scoping in queryset/list views prevents read leakage. This mixin
    closes the write-side gap where a malicious payload could reference a UUID
    from another institution.
    """

    def current_tenant(self):
        request = self.context.get("request") if hasattr(self, "context") else None
        return get_current_tenant(request) if request is not None else None

    def _ensure_same_tenant(self, attrs, field_name):
        tenant = self.current_tenant()
        value = attrs.get(field_name)
        if tenant is not None and value is not None and getattr(value, "tenant_id", None) != tenant.id:
            raise serializers.ValidationError({field_name: "Selected record does not belong to this institution."})


class AdmissionSessionSerializer(serializers.ModelSerializer):
    application_count = serializers.IntegerField(read_only=True)
    offering_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = AdmissionSession
        fields = [
            "id", "name", "academic_year", "status", "start_date", "end_date",
            "application_count", "offering_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "application_count", "offering_count", "created_at", "updated_at"]


class OfferingSerializer(TenantScopedRelationMixin, serializers.ModelSerializer):
    session_name = serializers.CharField(source="session.name", read_only=True)
    program_name = serializers.CharField(source="program.name", read_only=True)
    program_code = serializers.CharField(source="program.code", read_only=True)

    class Meta:
        model = AdmissionProgramOffering
        fields = [
            "id", "session", "session_name", "program", "program_name", "program_code",
            "seats", "eligibility", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "session_name", "program_name", "program_code", "created_at", "updated_at"]

    def validate(self, attrs):
        self._ensure_same_tenant(attrs, "session")
        self._ensure_same_tenant(attrs, "program")
        return attrs


class ApplicationFormSerializer(TenantScopedRelationMixin, serializers.ModelSerializer):
    session_name = serializers.CharField(source="session.name", read_only=True)
    field_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ApplicationForm
        fields = [
            "id", "session", "session_name", "name", "status", "field_count",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "session_name", "field_count", "created_at", "updated_at"]

    def validate(self, attrs):
        self._ensure_same_tenant(attrs, "session")
        return attrs


class ApplicationFormFieldSerializer(TenantScopedRelationMixin, serializers.ModelSerializer):
    form_name = serializers.CharField(source="form.name", read_only=True)

    class Meta:
        model = ApplicationFormField
        fields = [
            "id", "form", "form_name", "field_key", "label", "field_type",
            "is_required", "validation_rules", "options", "sequence", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "form_name", "created_at", "updated_at"]

    def validate(self, attrs):
        self._ensure_same_tenant(attrs, "form")
        return attrs


class FeeHeadSerializer(serializers.ModelSerializer):
    amount_rupees = serializers.SerializerMethodField()

    class Meta:
        model = FeeHead
        fields = ["id", "code", "name", "amount_paise", "amount_rupees", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "amount_rupees", "created_at", "updated_at"]

    def get_amount_rupees(self, obj):
        return round(obj.amount_paise / 100, 2)

    def validate_amount_paise(self, value):
        if value < 0:
            raise serializers.ValidationError("Amount cannot be negative.")
        return value


class ApplicationSerializer(TenantScopedRelationMixin, serializers.ModelSerializer):
    session_name = serializers.CharField(source="session.name", read_only=True)
    program_name = serializers.CharField(source="program.name", read_only=True)
    program_code = serializers.CharField(source="program.code", read_only=True)
    applicant_email = serializers.EmailField(source="applicant_user.email", read_only=True)
    applicant_name = serializers.CharField(source="applicant_user.full_name", read_only=True)
    latest_payment_status = serializers.SerializerMethodField()

    class Meta:
        model = Application
        fields = [
            "id", "session", "session_name", "program", "program_name", "program_code",
            "applicant_user", "applicant_email", "applicant_name", "application_number",
            "status", "form_data", "submitted_at", "latest_payment_status", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "session_name", "program_name", "program_code", "applicant_email",
            "applicant_name", "submitted_at", "latest_payment_status", "created_at", "updated_at",
        ]

    def validate(self, attrs):
        self._ensure_same_tenant(attrs, "session")
        self._ensure_same_tenant(attrs, "program")
        session = attrs.get("session") or getattr(self.instance, "session", None)
        program = attrs.get("program") or getattr(self.instance, "program", None)
        if session is not None and program is not None:
            if not AdmissionProgramOffering.objects.filter(
                tenant=session.tenant, session=session, program=program
            ).exists():
                raise serializers.ValidationError({"program": "Program is not offered in the selected admission session."})
        return attrs

    def get_latest_payment_status(self, obj):
        order = obj.tenant.payment_orders.filter(
            source_module="admissions", source_object_id=obj.id
        ).order_by("-created_at").first()
        if order is None:
            return None
        return {"order_id": str(order.id), "status": order.status, "amount_paise": order.amount_paise}
