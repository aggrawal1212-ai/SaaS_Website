# Generated for P7 Part 06 media job queue, archive retention, and restricted access policy.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("tenants", "0001_initial"),
        ("documents", "0005_derivative_maintenance_event_types"),
    ]

    operations = [
        migrations.AddField(
            model_name="fileasset",
            name="archived_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="fileasset",
            name="archive_retention_until",
            field=models.DateTimeField(
                blank=True,
                help_text="Earliest time when an archived file can be physically purged.",
                null=True,
            ),
        ),
        migrations.AddField(
            model_name="fileasset",
            name="physical_deleted_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="documentlifecycleevent",
            name="event_type",
            field=models.CharField(
                choices=[
                    ("uploaded", "Uploaded"),
                    ("updated", "Updated"),
                    ("visibility_changed", "Visibility changed"),
                    ("file_replaced", "File replaced"),
                    ("review_due", "Review due"),
                    ("expired", "Expired"),
                    ("archived", "Archived"),
                    ("downloaded", "Downloaded"),
                    ("public_downloaded", "Public downloaded"),
                    ("derivatives_queued", "Derivatives queued"),
                    ("derivatives_generated", "Derivatives generated"),
                    ("derivatives_failed", "Derivatives failed"),
                    ("derivatives_cleaned", "Derivatives cleaned"),
                    ("metadata_repaired", "Metadata repaired"),
                    ("media_job_queued", "Media job queued"),
                    ("media_job_started", "Media job started"),
                    ("media_job_retried", "Media job retried"),
                    ("media_job_completed", "Media job completed"),
                    ("media_job_failed", "Media job failed"),
                    ("archive_purged", "Archive purged"),
                ],
                max_length=32,
            ),
        ),
        migrations.CreateModel(
            name="MediaJob",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("job_type", models.CharField(choices=[("derivative_generate", "Generate derivatives"), ("derivative_queue", "Queue derivatives"), ("metadata_repair", "Repair metadata"), ("archive_purge", "Purge archived file")], max_length=32)),
                ("status", models.CharField(choices=[("queued", "Queued"), ("running", "Running"), ("succeeded", "Succeeded"), ("failed", "Failed"), ("cancelled", "Cancelled")], default="queued", max_length=16)),
                ("priority", models.PositiveSmallIntegerField(default=50)),
                ("attempts", models.PositiveSmallIntegerField(default=0)),
                ("max_attempts", models.PositiveSmallIntegerField(default=3)),
                ("scheduled_at", models.DateTimeField(blank=True, null=True)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("last_error", models.TextField(blank=True)),
                ("payload", models.JSONField(blank=True, default=dict)),
                ("result", models.JSONField(blank=True, default=dict)),
                ("asset", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="media_jobs", to="documents.fileasset")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_media_jobs", to=settings.AUTH_USER_MODEL)),
                ("tenant", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="media_jobs", to="tenants.tenant")),
            ],
            options={
                "ordering": ["priority", "created_at"],
                "indexes": [
                    models.Index(fields=["tenant", "status"], name="documents_m_tenant__5fbf0b_idx"),
                    models.Index(fields=["tenant", "job_type"], name="documents_m_tenant__b12b1d_idx"),
                    models.Index(fields=["asset", "status"], name="documents_m_asset_i_232d0d_idx"),
                ],
            },
        ),
    ]
