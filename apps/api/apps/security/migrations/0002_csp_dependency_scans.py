# Generated for P10 Part 3 security closeout hardening.
import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_initial"),
        ("security", "0001_initial"),
        ("tenants", "0002_domain_launch_fields"),
    ]

    operations = [
        migrations.CreateModel(
            name="CspViolationReport",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("status", models.CharField(choices=[("new", "New"), ("reviewed", "Reviewed"), ("ignored", "Ignored")], default="new", max_length=24)),
                ("disposition", models.CharField(blank=True, max_length=32)),
                ("effective_directive", models.CharField(blank=True, max_length=160)),
                ("violated_directive", models.CharField(blank=True, max_length=240)),
                ("blocked_uri", models.TextField(blank=True)),
                ("document_uri", models.TextField(blank=True)),
                ("referrer", models.TextField(blank=True)),
                ("source_file", models.TextField(blank=True)),
                ("line_number", models.PositiveIntegerField(blank=True, null=True)),
                ("column_number", models.PositiveIntegerField(blank=True, null=True)),
                ("user_agent_hash", models.CharField(blank=True, db_index=True, max_length=128)),
                ("ip_hash", models.CharField(blank=True, db_index=True, max_length=128)),
                ("sample", models.TextField(blank=True)),
                ("raw_report", models.JSONField(blank=True, default=dict)),
                ("reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("reviewed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="reviewed_csp_reports", to="accounts.user")),
                ("tenant", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="csp_violation_reports", to="tenants.tenant")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="DependencyScanRun",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("scan_type", models.CharField(choices=[("backend", "Backend Python"), ("frontend", "Frontend Node"), ("all", "All manifests")], default="all", max_length=24)),
                ("status", models.CharField(choices=[("pending", "Pending"), ("skipped", "Skipped"), ("running", "Running"), ("passed", "Passed"), ("warning", "Warning"), ("failed", "Failed"), ("error", "Error")], default="pending", max_length=24)),
                ("tool", models.CharField(blank=True, max_length=80)),
                ("command", models.JSONField(blank=True, default=list)),
                ("manifest_paths", models.JSONField(blank=True, default=list)),
                ("findings", models.JSONField(blank=True, default=dict)),
                ("stdout_summary", models.TextField(blank=True)),
                ("stderr_summary", models.TextField(blank=True)),
                ("exit_code", models.IntegerField(blank=True, null=True)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("triggered_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="triggered_dependency_scans", to="accounts.user")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddIndex("cspviolationreport", models.Index(fields=["tenant", "status"], name="cspreport_tenant_status_idx")),
        migrations.AddIndex("cspviolationreport", models.Index(fields=["effective_directive"], name="cspreport_directive_idx")),
        migrations.AddIndex("cspviolationreport", models.Index(fields=["created_at"], name="cspreport_created_idx")),
        migrations.AddIndex("dependencyscanrun", models.Index(fields=["scan_type", "status"], name="depscan_type_status_idx")),
        migrations.AddIndex("dependencyscanrun", models.Index(fields=["created_at"], name="depscan_created_idx")),
    ]
