from rest_framework import serializers

from .models import Module, TenantModule


class ModuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Module
        fields = ["id", "code", "name", "description", "category", "is_core", "is_active"]


class TenantModuleSerializer(serializers.ModelSerializer):
    module = ModuleSerializer(read_only=True)
    can_disable = serializers.SerializerMethodField()
    safety_note = serializers.SerializerMethodField()

    class Meta:
        model = TenantModule
        fields = [
            "id",
            "module",
            "is_enabled",
            "settings",
            "enabled_at",
            "can_disable",
            "safety_note",
        ]

    def get_can_disable(self, obj):
        return not obj.module.is_core

    def get_safety_note(self, obj):
        if obj.module.is_core:
            return "Mandatory foundation module. It cannot be disabled for a tenant."
        if obj.module.code in {"ADMISSIONS", "PAYMENTS"}:
            return "Optional future-ready module. Enable only when related local workflows are being tested."
        return "Optional module. It can be enabled tenant-wise without changing code."


class TenantModuleUpdateSerializer(serializers.Serializer):
    is_enabled = serializers.BooleanField(required=False)
    settings = serializers.JSONField(required=False)

    def validate(self, attrs):
        if "is_enabled" not in attrs and "settings" not in attrs:
            raise serializers.ValidationError("Provide is_enabled and/or settings.")
        return attrs
