# Generated for P7 Part 07 direct-to-cloud upload preparation.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("tenants", "0001_initial"),
        ("documents", "0006_media_jobs_retention_restricted"),
    ]

    operations = [
        migrations.CreateModel(
            name="DirectUploadSession",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("provider", models.CharField(choices=[("local", "Local"), ("s3", "Amazon S3"), ("gcs", "Google Cloud Storage")], max_length=12)),
                ("status", models.CharField(choices=[("prepared", "Prepared"), ("unsupported", "Unsupported"), ("completed", "Completed"), ("expired", "Expired"), ("failed", "Failed")], default="prepared", max_length=16)),
                ("original_filename", models.CharField(max_length=255)),
                ("mime_type", models.CharField(blank=True, max_length=128)),
                ("size_bytes", models.BigIntegerField(default=0)),
                ("visibility", models.CharField(choices=[("public", "Public"), ("tenant_private", "Tenant Private"), ("restricted", "Restricted")], default="tenant_private", max_length=16)),
                ("storage_path", models.CharField(blank=True, max_length=512)),
                ("upload_url", models.TextField(blank=True)),
                ("upload_fields", models.JSONField(blank=True, default=dict)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("policy", models.JSONField(blank=True, default=dict)),
                ("expires_at", models.DateTimeField()),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("error_message", models.TextField(blank=True)),
                ("asset", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="direct_upload_sessions", to="documents.fileasset")),
                ("category", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="direct_upload_sessions", to="documents.documentcategory")),
                ("requested_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="direct_upload_sessions", to=settings.AUTH_USER_MODEL)),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="direct_upload_sessions", to="tenants.tenant")),
            ],
            options={
                "ordering": ["-created_at"],
                "indexes": [
                    models.Index(fields=["tenant", "status"], name="documents_d_tenant__77322b_idx"),
                    models.Index(fields=["tenant", "provider"], name="documents_d_tenant__06c3ee_idx"),
                    models.Index(fields=["expires_at"], name="documents_d_expires_6d4d44_idx"),
                ],
            },
        ),
    ]
