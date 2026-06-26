# Generated during P7 Part 12 media operations hardening.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("tenants", "0001_initial"),
        ("documents", "0010_document_owner_reminders_direct_event"),
    ]

    operations = [
        migrations.CreateModel(
            name="DirectUploadProviderEventLog",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("provider", models.CharField(blank=True, max_length=24)),
                ("shape", models.CharField(blank=True, max_length=64)),
                ("event_reference", models.CharField(blank=True, max_length=200)),
                ("storage_path", models.CharField(blank=True, max_length=512)),
                ("status", models.CharField(choices=[("received", "Received"), ("processed", "Processed"), ("failed", "Failed"), ("replayed", "Replayed")], default="received", max_length=16)),
                ("signature_status", models.CharField(blank=True, default="not_checked", max_length=32)),
                ("signature_detail", models.CharField(blank=True, max_length=255)),
                ("payload", models.JSONField(blank=True, default=dict)),
                ("result", models.JSONField(blank=True, default=dict)),
                ("error_message", models.TextField(blank=True)),
                ("replay_count", models.PositiveIntegerField(default=0)),
                ("last_replayed_at", models.DateTimeField(blank=True, null=True)),
                ("asset", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="provider_event_logs", to="documents.fileasset")),
                ("last_replayed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="replayed_direct_upload_provider_events", to=settings.AUTH_USER_MODEL)),
                ("session", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="provider_event_logs", to="documents.directuploadsession")),
                ("tenant", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="direct_upload_provider_event_logs", to="tenants.tenant")),
            ],
            options={
                "ordering": ["-created_at"],
            },
        ),
        migrations.CreateModel(
            name="MediaAuditReportDelivery",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("period_days", models.PositiveIntegerField(default=30)),
                ("recipient_email", models.EmailField(blank=True, max_length=254)),
                ("status", models.CharField(choices=[("queued", "Queued"), ("sent", "Sent"), ("skipped", "Skipped"), ("failed", "Failed")], default="queued", max_length=16)),
                ("dry_run", models.BooleanField(default=False)),
                ("report_summary", models.JSONField(blank=True, default=dict)),
                ("delivery_metadata", models.JSONField(blank=True, default=dict)),
                ("sent_at", models.DateTimeField(blank=True, null=True)),
                ("error_message", models.TextField(blank=True)),
                ("requested_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="requested_media_audit_report_deliveries", to=settings.AUTH_USER_MODEL)),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="media_audit_report_deliveries", to="tenants.tenant")),
            ],
            options={
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddIndex(
            model_name="directuploadprovidereventlog",
            index=models.Index(fields=["tenant", "status"], name="documents_d_tenant__78bc92_idx"),
        ),
        migrations.AddIndex(
            model_name="directuploadprovidereventlog",
            index=models.Index(fields=["session", "status"], name="documents_d_session_9492da_idx"),
        ),
        migrations.AddIndex(
            model_name="directuploadprovidereventlog",
            index=models.Index(fields=["storage_path"], name="documents_d_storage_7f60c3_idx"),
        ),
        migrations.AddIndex(
            model_name="mediaauditreportdelivery",
            index=models.Index(fields=["tenant", "status"], name="documents_m_tenant__9d2b3a_idx"),
        ),
        migrations.AddIndex(
            model_name="mediaauditreportdelivery",
            index=models.Index(fields=["tenant", "created_at"], name="documents_m_tenant__a8f18a_idx"),
        ),
    ]
