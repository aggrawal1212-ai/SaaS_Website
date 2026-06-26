# Generated for P7 Part 09 provider execution, billing hooks, and access notifications.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("tenants", "0001_initial"),
        ("documents", "0008_media_quota_direct_scan_cdn_restricted_access"),
    ]

    operations = [
        migrations.AddField(
            model_name="cdninvalidationrequest",
            name="execution_mode",
            field=models.CharField(blank=True, default="dry_run", max_length=16),
        ),
        migrations.AddField(
            model_name="cdninvalidationrequest",
            name="provider_reference",
            field=models.CharField(blank=True, max_length=200),
        ),
        migrations.AddField(
            model_name="cdninvalidationrequest",
            name="completed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="restricteddocumentaccessgrant",
            name="notification_status",
            field=models.CharField(blank=True, default="pending", max_length=24),
        ),
        migrations.AddField(
            model_name="restricteddocumentaccessgrant",
            name="notification_sent_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="restricteddocumentaccessgrant",
            name="notification_error",
            field=models.TextField(blank=True),
        ),
        migrations.CreateModel(
            name="MediaBillingEvent",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("event_type", models.CharField(choices=[("upload_bytes", "Upload bytes"), ("public_download", "Public download"), ("private_download", "Private download"), ("storage_snapshot", "Storage snapshot"), ("quota_warning", "Quota warning"), ("quota_blocked", "Quota blocked")], max_length=32)),
                ("status", models.CharField(choices=[("queued", "Queued"), ("sent", "Sent"), ("skipped", "Skipped"), ("failed", "Failed")], default="queued", max_length=16)),
                ("quantity", models.BigIntegerField(default=0)),
                ("unit", models.CharField(blank=True, default="count", max_length=32)),
                ("idempotency_key", models.CharField(blank=True, max_length=200)),
                ("external_reference", models.CharField(blank=True, max_length=200)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("emitted_at", models.DateTimeField(blank=True, null=True)),
                ("error_message", models.TextField(blank=True)),
                ("asset", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="media_billing_events", to="documents.fileasset")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="media_billing_events", to="tenants.tenant")),
            ],
            options={
                "ordering": ["-created_at"],
                "indexes": [models.Index(fields=["tenant", "event_type"], name="documents_m_tenant__77d0aa_idx"), models.Index(fields=["tenant", "status"], name="documents_m_tenant__aeeb62_idx"), models.Index(fields=["asset", "event_type"], name="documents_m_asset_i_8776b3_idx")],
                "constraints": [models.UniqueConstraint(condition=~models.Q(idempotency_key=""), fields=("tenant", "idempotency_key"), name="uniq_media_billing_event_idempotency")],
            },
        ),
    ]
