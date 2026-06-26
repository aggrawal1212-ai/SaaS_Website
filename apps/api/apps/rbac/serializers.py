from django.db import transaction
from rest_framework import serializers

from apps.tenants.middleware import get_current_tenant

from .models import Permission, Role, RolePermission


class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Permission
        fields = ["id", "code", "name", "module_code", "description"]


class RoleSerializer(serializers.ModelSerializer):
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = ["id", "code", "name", "scope", "is_system_role", "permissions"]

    def get_permissions(self, obj):
        return list(
            Permission.objects.filter(role_permissions__role=obj)
            .order_by("code")
            .values_list("code", flat=True)
        )


class RoleWriteSerializer(serializers.ModelSerializer):
    permission_codes = serializers.ListField(
        child=serializers.CharField(max_length=100),
        required=False,
        allow_empty=True,
        write_only=True,
    )

    class Meta:
        model = Role
        fields = ["id", "code", "name", "scope", "permission_codes", "is_system_role"]
        read_only_fields = ["id", "is_system_role"]

    def validate_code(self, value):
        value = value.strip().upper().replace(" ", "_")
        if not value:
            raise serializers.ValidationError("Role code is required.")
        if value.startswith("MASTER_"):
            raise serializers.ValidationError("MASTER_* role codes are reserved for platform roles.")
        tenant = get_current_tenant(self.context["request"])
        duplicate = Role.objects.filter(code=value).filter(tenant__isnull=True).exists()
        if not duplicate and tenant is not None:
            duplicate = Role.objects.filter(code=value, tenant=tenant).exclude(
                pk=getattr(self.instance, "pk", None)
            ).exists()
        if duplicate:
            raise serializers.ValidationError("This role code is already used by a system or tenant role.")
        return value

    def validate_permission_codes(self, permission_codes):
        if not permission_codes:
            return []
        found = set(
            Permission.objects.filter(code__in=permission_codes).values_list("code", flat=True)
        )
        missing = sorted(set(permission_codes) - found)
        if missing:
            raise serializers.ValidationError(f"Unknown permissions: {', '.join(missing)}")
        return list(dict.fromkeys(permission_codes))

    def validate(self, attrs):
        if self.instance and self.instance.is_system_role:
            raise serializers.ValidationError("System roles cannot be edited from tenant admin.")
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        permission_codes = validated_data.pop("permission_codes", [])
        tenant = get_current_tenant(self.context["request"])
        role = Role.objects.create(tenant=tenant, is_system_role=False, **validated_data)
        self._sync_permissions(role, permission_codes)
        return role

    @transaction.atomic
    def update(self, instance, validated_data):
        permission_codes = validated_data.pop("permission_codes", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if permission_codes is not None:
            self._sync_permissions(instance, permission_codes)
        return instance

    def _sync_permissions(self, role, permission_codes):
        RolePermission.objects.filter(role=role).delete()
        if not permission_codes:
            return
        permissions = Permission.objects.filter(code__in=permission_codes)
        RolePermission.objects.bulk_create(
            [RolePermission(role=role, permission=permission) for permission in permissions],
            ignore_conflicts=True,
        )

    def to_representation(self, instance):
        return RoleSerializer(instance).data
