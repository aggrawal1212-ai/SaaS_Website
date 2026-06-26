from rest_framework import serializers

from .models import AuditLog
from .services import audit_action_label, audit_category_for_action, audit_risk_for_action, audit_summary_text


class AuditActorSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    email = serializers.EmailField()
    full_name = serializers.CharField()


class AuditTenantSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    slug = serializers.CharField()
    name = serializers.CharField()


class AuditLogSerializer(serializers.ModelSerializer):
    actor = serializers.SerializerMethodField()
    tenant_summary = serializers.SerializerMethodField()
    changed_fields = serializers.SerializerMethodField()
    category = serializers.SerializerMethodField()
    category_label = serializers.SerializerMethodField()
    risk_level = serializers.SerializerMethodField()
    action_label = serializers.SerializerMethodField()
    actor_display = serializers.SerializerMethodField()
    object_label = serializers.SerializerMethodField()
    summary = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "tenant_summary",
            "actor",
            "actor_display",
            "action",
            "action_label",
            "category",
            "category_label",
            "risk_level",
            "object_type",
            "object_id",
            "object_label",
            "summary",
            "before_data",
            "after_data",
            "changed_fields",
            "ip_address",
            "user_agent",
            "created_at",
        ]

    def get_actor(self, obj):
        if obj.actor_user is None:
            return None
        return {
            "id": obj.actor_user.id,
            "email": obj.actor_user.email,
            "full_name": obj.actor_user.full_name,
        }

    def get_actor_display(self, obj):
        if obj.actor_user is None:
            return "System/anonymous"
        return obj.actor_user.full_name or obj.actor_user.email

    def get_tenant_summary(self, obj):
        if obj.tenant is None:
            return None
        return {"id": obj.tenant.id, "slug": obj.tenant.slug, "name": obj.tenant.name}

    def get_changed_fields(self, obj):
        before = obj.before_data if isinstance(obj.before_data, dict) else {}
        after = obj.after_data if isinstance(obj.after_data, dict) else {}
        keys = sorted(set(before.keys()) | set(after.keys()))
        return [key for key in keys if before.get(key) != after.get(key)]

    def get_category(self, obj):
        return audit_category_for_action(obj.action)["key"]

    def get_category_label(self, obj):
        return audit_category_for_action(obj.action)["label"]

    def get_risk_level(self, obj):
        return audit_risk_for_action(obj.action)

    def get_action_label(self, obj):
        return audit_action_label(obj.action)

    def get_object_label(self, obj):
        after = obj.after_data if isinstance(obj.after_data, dict) else {}
        before = obj.before_data if isinstance(obj.before_data, dict) else {}
        source = after or before
        for key in ["title", "name", "label", "slug", "section_key", "original_filename", "user_email"]:
            value = source.get(key)
            if value:
                return str(value)
        if obj.object_type and obj.object_id:
            return f"{obj.object_type} {str(obj.object_id)[:8]}"
        return obj.object_type or "Record"

    def get_summary(self, obj):
        return audit_summary_text(
            obj.action,
            object_type=obj.object_type,
            actor_display=self.get_actor_display(obj),
        )
