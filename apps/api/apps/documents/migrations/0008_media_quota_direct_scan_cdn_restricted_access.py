# Generated for P7 Part 08 media quota, direct-upload scan, CDN invalidation, and restricted-access workflow.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("tenants", "0001_initial"),
        ("documents", "0007_direct_upload_sessions"),
    ]

    operations = [
        migrations.AddField(
            model_name="directuploadsession",
            name="object_verified_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="directuploadsession",
            name="object_size_bytes",
            field=models.BigIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="directuploadsession",
            name="object_checksum",
            field=models.CharField(blank=True, max_length=128),
        ),
        migrations.AddField(
            model_name="directuploadsession",
            name="scan_status",
            field=models.CharField(blank=True, default="pending", max_length=16),
        ),
        migrations.AddField(
            model_name="directuploadsession",
            name="scan_engine",
            field=models.CharField(blank=True, max_length=80),
        ),
        migrations.AddField(
            model_name="directuploadsession",
            name="scan_reference",
            field=models.CharField(blank=True, max_length=160),
        ),
        migrations.AddField(
            model_name="directuploadsession",
            name="scan_completed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name="TenantMediaQuota",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("max_storage_bytes", models.BigIntegerField(default=0, help_text="0 disables the total storage quota.")),
                ("max_file_count", models.PositiveIntegerField(default=0, help_text="0 disables the file-count quota.")),
                ("max_public_storage_bytes", models.BigIntegerField(default=0, help_text="0 disables the public-media quota.")),
                ("max_private_storage_bytes", models.BigIntegerField(default=0, help_text="0 disables the private/restricted-media quota.")),
                ("max_bytes_by_category", models.JSONField(blank=True, default=dict)),
                ("warning_threshold_percent", models.PositiveSmallIntegerField(default=80)),
                ("is_enforced", models.BooleanField(default=True)),
                ("tenant", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="media_quota", to="tenants.tenant")),
            ],
        ),
        migrations.CreateModel(
            name="CDNInvalidationRequest",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("provider", models.CharField(choices=[("none", "None"), ("cloudflare", "Cloudflare"), ("cloudfront", "AWS CloudFront"), ("gcp_cdn", "Google Cloud CDN")], default="none", max_length=16)),
                ("status", models.CharField(choices=[("pending", "Pending"), ("sent", "Sent"), ("unsupported", "Unsupported"), ("failed", "Failed"), ("skipped", "Skipped")], default="pending", max_length=16)),
                ("paths", models.JSONField(blank=True, default=list)),
                ("reason", models.CharField(blank=True, max_length=160)),
                ("result", models.JSONField(blank=True, default=dict)),
                ("sent_at", models.DateTimeField(blank=True, null=True)),
                ("error_message", models.TextField(blank=True)),
                ("asset", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="cdn_invalidation_requests", to="documents.fileasset")),
                ("requested_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="cdn_invalidation_requests", to=settings.AUTH_USER_MODEL)),
                ("tenant", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="cdn_invalidation_requests", to="tenants.tenant")),
            ],
            options={
                "ordering": ["-created_at"],
                "indexes": [models.Index(fields=["tenant", "status"], name="documents_c_tenant__8d0880_idx"), models.Index(fields=["asset", "status"], name="documents_c_asset_i_5fc5e5_idx")],
            },
        ),
        migrations.CreateModel(
            name="RestrictedDocumentAccessGrant",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("status", models.CharField(choices=[("requested", "Requested"), ("approved", "Approved"), ("denied", "Denied"), ("revoked", "Revoked"), ("expired", "Expired")], default="requested", max_length=16)),
                ("reason", models.TextField(blank=True)),
                ("review_note", models.TextField(blank=True)),
                ("expires_at", models.DateTimeField(blank=True, null=True)),
                ("reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("asset", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="restricted_access_grants", to="documents.fileasset")),
                ("requested_by", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="restricted_document_access_requests", to=settings.AUTH_USER_MODEL)),
                ("reviewed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="reviewed_restricted_document_access_requests", to=settings.AUTH_USER_MODEL)),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="restricted_document_access_grants", to="tenants.tenant")),
            ],
            options={
                "ordering": ["-created_at"],
                "indexes": [models.Index(fields=["tenant", "status"], name="documents_r_tenant__bc5a1d_idx"), models.Index(fields=["asset", "status"], name="documents_r_asset_i_e90620_idx"), models.Index(fields=["requested_by", "status"], name="documents_r_request_ffc5ce_idx")],
            },
        ),
    ]
