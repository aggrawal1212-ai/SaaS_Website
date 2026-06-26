from rest_framework import serializers

from apps.tenants.middleware import get_current_tenant

from .models import PeopleProfile


def _request_tenant(serializer):
    request = serializer.context.get("request")
    return get_current_tenant(request) if request is not None else None


class PeopleProfileSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    photo_file_name = serializers.CharField(source="photo_file.original_filename", read_only=True)

    class Meta:
        model = PeopleProfile
        fields = [
            "id", "user", "department", "department_name", "full_name", "photo_file", "photo_file_name", "email",
            "phone", "designation", "teaching_years", "employee_code", "bio", "extra_data", "profile_type", "status", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "department_name", "photo_file_name", "created_at", "updated_at"]

    def validate_department(self, department):
        tenant = _request_tenant(self)
        if department is not None and tenant is not None and department.tenant_id != tenant.id:
            raise serializers.ValidationError("Selected department does not belong to the current tenant.")
        return department

    def validate_photo_file(self, photo_file):
        tenant = _request_tenant(self)
        if photo_file is not None and tenant is not None and photo_file.tenant_id not in (tenant.id, None):
            raise serializers.ValidationError("Selected file does not belong to the current tenant.")
        return photo_file
