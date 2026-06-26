from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    recipient_email = serializers.EmailField(source="recipient_user.email", read_only=True)
    recipient_name = serializers.CharField(source="recipient_user.full_name", read_only=True)

    class Meta:
        model = Notification
        fields = [
            "id",
            "recipient_user",
            "recipient_email",
            "recipient_name",
            "category",
            "severity",
            "status",
            "title",
            "message",
            "action_url",
            "source_type",
            "source_id",
            "dedupe_key",
            "metadata",
            "due_at",
            "read_at",
            "archived_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
