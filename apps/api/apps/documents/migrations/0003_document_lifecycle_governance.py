# Generated for P7 Part 02 document lifecycle governance.

import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("documents", "0002_initial"),
        ("tenants", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="fileasset",
            name="document_owner",
            field=models.ForeignKey(
                blank=True,
                help_text="Tenant user accountable for review/replacement of this document.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="owned_file_assets",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="fileasset",
            name="lifecycle_status",
            field=models.CharField(
                choices=[
                    ("active", "Active"),
                    ("review_due", "Review due"),
                    ("expired", "Expired"),
                    ("archived", "Archived"),
                    ("replaced", "Replaced"),
                ],
                default="active",
                max_length=16,
            ),
        ),
        migrations.AddField(
            model_name="fileasset",
            name="review_due_at",
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="fileasset",
            name="expires_at",
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="fileasset",
            name="version_number",
            field=models.PositiveIntegerField(default=1),
        ),
        migrations.AddField(
            model_name="fileasset",
            name="is_current_version",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="fileasset",
            name="replaced_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="replaced_assets",
                to="documents.fileasset",
            ),
        ),
        migrations.CreateModel(
            name="FileAssetVersion",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("version_number", models.PositiveIntegerField()),
                ("original_filename", models.CharField(max_length=255)),
                ("mime_type", models.CharField(blank=True, max_length=128)),
                ("size_bytes", models.BigIntegerField(default=0)),
                ("storage_backend", models.CharField(choices=[("local", "Local"), ("s3", "S3"), ("gcs", "Gcs")], default="local", max_length=8)),
                ("storage_path", models.CharField(blank=True, max_length=512)),
                ("checksum", models.CharField(blank=True, max_length=128)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("change_reason", models.CharField(blank=True, max_length=255)),
                ("preserved_public_url", models.BooleanField(default=False)),
                ("asset", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="versions", to="documents.fileasset")),
                ("replaced_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_file_asset_versions", to=settings.AUTH_USER_MODEL)),
                ("tenant", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="file_asset_versions", to="tenants.tenant")),
                ("uploaded_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="uploaded_file_asset_versions", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ["-version_number", "-created_at"],
            },
        ),
        migrations.CreateModel(
            name="DocumentLifecycleEvent",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("event_type", models.CharField(choices=[("uploaded", "Uploaded"), ("updated", "Updated"), ("visibility_changed", "Visibility changed"), ("file_replaced", "File replaced"), ("review_due", "Review due"), ("expired", "Expired"), ("archived", "Archived"), ("downloaded", "Downloaded")], max_length=32)),
                ("before_data", models.JSONField(blank=True, default=dict)),
                ("after_data", models.JSONField(blank=True, default=dict)),
                ("note", models.CharField(blank=True, max_length=255)),
                ("actor", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="document_lifecycle_events", to=settings.AUTH_USER_MODEL)),
                ("asset", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="lifecycle_events", to="documents.fileasset")),
                ("tenant", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="document_lifecycle_events", to="tenants.tenant")),
            ],
            options={
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddConstraint(
            model_name="fileassetversion",
            constraint=models.UniqueConstraint(fields=("asset", "version_number"), name="uniq_file_asset_version_number"),
        ),
        migrations.AddIndex(
            model_name="documentlifecycleevent",
            index=models.Index(fields=["tenant", "event_type"], name="documents_d_tenant__12f6c0_idx"),
        ),
        migrations.AddIndex(
            model_name="documentlifecycleevent",
            index=models.Index(fields=["asset", "event_type"], name="documents_d_asset_i_188f1c_idx"),
        ),
    ]
