# Generated for P9 Part 3 audit and support operations foundation.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone
import uuid


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("observability", "0002_public_analytics_event"),
        ("tenants", "0002_domain_launch_fields"),
    ]

    operations = [
        migrations.CreateModel(
            name="SupportAccessGrant",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("status", models.CharField(choices=[("requested", "Requested"), ("approved", "Approved"), ("declined", "Declined"), ("revoked", "Revoked"), ("expired", "Expired")], default="requested", max_length=16)),
                ("scope", models.CharField(default="read_only_support", max_length=120)),
                ("reason", models.TextField()),
                ("starts_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("expires_at", models.DateTimeField()),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("revoked_at", models.DateTimeField(blank=True, null=True)),
                ("last_used_at", models.DateTimeField(blank=True, null=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("approved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="approved_support_access_grants", to=settings.AUTH_USER_MODEL)),
                ("requested_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="requested_support_access_grants", to=settings.AUTH_USER_MODEL)),
                ("revoked_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="revoked_support_access_grants", to=settings.AUTH_USER_MODEL)),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="support_access_grants", to="tenants.tenant")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="SupportNote",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("note_type", models.CharField(choices=[("general", "General"), ("incident", "Incident"), ("domain", "Domain / DNS"), ("launch", "Launch support"), ("media", "Media / storage"), ("billing", "Billing"), ("access", "Access / user issue")], default="general", max_length=24)),
                ("priority", models.CharField(choices=[("info", "Info"), ("warning", "Warning"), ("high", "High"), ("critical", "Critical")], default="info", max_length=16)),
                ("status", models.CharField(choices=[("open", "Open"), ("follow_up", "Follow up"), ("closed", "Closed")], default="open", max_length=16)),
                ("title", models.CharField(max_length=255)),
                ("body", models.TextField(blank=True)),
                ("is_pinned", models.BooleanField(default=False)),
                ("follow_up_at", models.DateTimeField(blank=True, null=True)),
                ("closed_at", models.DateTimeField(blank=True, null=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("author_user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="authored_support_notes", to=settings.AUTH_USER_MODEL)),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="support_notes", to="tenants.tenant")),
            ],
            options={"ordering": ["-is_pinned", "-created_at"]},
        ),
        migrations.AddIndex(model_name="supportaccessgrant", index=models.Index(fields=["tenant", "status"], name="obs_support_access_status_idx")),
        migrations.AddIndex(model_name="supportaccessgrant", index=models.Index(fields=["requested_by", "status"], name="obs_support_access_req_idx")),
        migrations.AddIndex(model_name="supportaccessgrant", index=models.Index(fields=["expires_at"], name="obs_support_access_exp_idx")),
        migrations.AddIndex(model_name="supportnote", index=models.Index(fields=["tenant", "status"], name="obs_support_note_status_idx")),
        migrations.AddIndex(model_name="supportnote", index=models.Index(fields=["tenant", "priority"], name="obs_support_note_prio_idx")),
        migrations.AddIndex(model_name="supportnote", index=models.Index(fields=["follow_up_at"], name="obs_support_note_follow_idx")),
    ]
