# Generated for P9 Part 1 observability foundation.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone
import uuid


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("tenants", "0002_domain_launch_fields"),
    ]

    operations = [
        migrations.CreateModel(
            name="AlertEvent",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("alert_type", models.CharField(max_length=100)),
                ("severity", models.CharField(choices=[("info", "Info"), ("warning", "Warning"), ("high", "High"), ("critical", "Critical")], default="warning", max_length=16)),
                ("status", models.CharField(choices=[("open", "Open"), ("acknowledged", "Acknowledged"), ("resolved", "Resolved")], default="open", max_length=16)),
                ("source", models.CharField(blank=True, max_length=100)),
                ("object_key", models.CharField(blank=True, max_length=200)),
                ("title", models.CharField(max_length=255)),
                ("message", models.TextField(blank=True)),
                ("context", models.JSONField(blank=True, default=dict)),
                ("triggered_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("acknowledged_at", models.DateTimeField(blank=True, null=True)),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                ("acknowledged_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="acknowledged_alert_events", to=settings.AUTH_USER_MODEL)),
                ("resolved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="resolved_alert_events", to=settings.AUTH_USER_MODEL)),
                ("tenant", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="alert_events", to="tenants.tenant")),
            ],
            options={"ordering": ["-triggered_at"]},
        ),
        migrations.CreateModel(
            name="BackgroundJobMetric",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("task_id", models.CharField(blank=True, db_index=True, max_length=160)),
                ("task_name", models.CharField(max_length=255)),
                ("queue", models.CharField(blank=True, max_length=120)),
                ("status", models.CharField(choices=[("started", "Started"), ("succeeded", "Succeeded"), ("failed", "Failed"), ("retried", "Retried"), ("unknown", "Unknown")], default="unknown", max_length=16)),
                ("duration_ms", models.FloatField(blank=True, null=True)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("error_class", models.CharField(blank=True, max_length=160)),
                ("error_message", models.TextField(blank=True)),
                ("context", models.JSONField(blank=True, default=dict)),
                ("tenant", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="background_job_metrics", to="tenants.tenant")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="ErrorEvent",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("source", models.CharField(choices=[("api", "API"), ("celery", "Background job"), ("system", "System")], default="api", max_length=16)),
                ("severity", models.CharField(choices=[("info", "Info"), ("warning", "Warning"), ("error", "Error"), ("critical", "Critical")], default="error", max_length=16)),
                ("status", models.CharField(choices=[("open", "Open"), ("resolved", "Resolved"), ("ignored", "Ignored")], default="open", max_length=16)),
                ("request_id", models.CharField(blank=True, db_index=True, max_length=64)),
                ("method", models.CharField(blank=True, max_length=12)),
                ("path", models.CharField(blank=True, max_length=512)),
                ("status_code", models.PositiveSmallIntegerField(default=500)),
                ("exception_class", models.CharField(max_length=160)),
                ("message", models.TextField(blank=True)),
                ("fingerprint", models.CharField(db_index=True, max_length=128)),
                ("traceback_hash", models.CharField(blank=True, max_length=128)),
                ("context", models.JSONField(blank=True, default=dict)),
                ("first_seen_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("last_seen_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("occurrence_count", models.PositiveIntegerField(default=1)),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                ("actor_user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="error_events", to=settings.AUTH_USER_MODEL)),
                ("resolved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="resolved_error_events", to=settings.AUTH_USER_MODEL)),
                ("tenant", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="error_events", to="tenants.tenant")),
            ],
            options={"ordering": ["-last_seen_at"]},
        ),
        migrations.CreateModel(
            name="RequestMetric",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("request_id", models.CharField(blank=True, db_index=True, max_length=64)),
                ("method", models.CharField(max_length=12)),
                ("path", models.CharField(max_length=512)),
                ("host", models.CharField(blank=True, max_length=255)),
                ("status_code", models.PositiveSmallIntegerField(default=0)),
                ("duration_ms", models.FloatField(default=0)),
                ("is_error", models.BooleanField(default=False)),
                ("ip_address", models.CharField(blank=True, max_length=64)),
                ("user_agent", models.TextField(blank=True)),
                ("actor_user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="request_metrics", to=settings.AUTH_USER_MODEL)),
                ("tenant", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="request_metrics", to="tenants.tenant")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddIndex(model_name="alertevent", index=models.Index(fields=["tenant", "status"], name="obs_alert_tenant_status_idx")),
        migrations.AddIndex(model_name="alertevent", index=models.Index(fields=["tenant", "severity"], name="obs_alert_tenant_sev_idx")),
        migrations.AddIndex(model_name="alertevent", index=models.Index(fields=["alert_type", "status"], name="obs_alert_type_status_idx")),
        migrations.AddIndex(model_name="backgroundjobmetric", index=models.Index(fields=["tenant", "status"], name="obs_job_tenant_status_idx")),
        migrations.AddIndex(model_name="backgroundjobmetric", index=models.Index(fields=["task_name", "status"], name="obs_job_task_status_idx")),
        migrations.AddIndex(model_name="backgroundjobmetric", index=models.Index(fields=["created_at"], name="obs_job_created_idx")),
        migrations.AddIndex(model_name="errorevent", index=models.Index(fields=["tenant", "status"], name="obs_error_tenant_status_idx")),
        migrations.AddIndex(model_name="errorevent", index=models.Index(fields=["tenant", "severity"], name="obs_error_tenant_sev_idx")),
        migrations.AddIndex(model_name="errorevent", index=models.Index(fields=["source", "status"], name="obs_error_source_status_idx")),
        migrations.AddIndex(model_name="errorevent", index=models.Index(fields=["last_seen_at"], name="obs_error_last_seen_idx")),
        migrations.AddIndex(model_name="requestmetric", index=models.Index(fields=["tenant", "created_at"], name="obs_req_tenant_created_idx")),
        migrations.AddIndex(model_name="requestmetric", index=models.Index(fields=["tenant", "status_code"], name="obs_req_tenant_status_idx")),
        migrations.AddIndex(model_name="requestmetric", index=models.Index(fields=["path"], name="obs_req_path_idx")),
        migrations.AddIndex(model_name="requestmetric", index=models.Index(fields=["is_error", "created_at"], name="obs_req_error_created_idx")),
    ]
