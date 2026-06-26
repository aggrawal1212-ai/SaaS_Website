# Generated for P10 Part 2 security/privacy foundation.
import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("accounts", "0002_initial"),
        ("tenants", "0002_domain_launch_fields"),
    ]

    operations = [
        migrations.CreateModel(
            name="SecurityControlAssessment",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("scope", models.CharField(choices=[("platform", "Platform"), ("tenant", "Institution")], default="platform", max_length=16)),
                ("control_key", models.CharField(max_length=120)),
                ("category", models.CharField(choices=[("authentication", "Authentication"), ("session", "Session management"), ("access_control", "Access control"), ("input_validation", "Input validation"), ("file_upload", "File upload"), ("api_protection", "API protection"), ("configuration", "Configuration"), ("privacy", "Privacy"), ("logging", "Logging and audit"), ("infrastructure", "Infrastructure")], max_length=32)),
                ("title", models.CharField(max_length=220)),
                ("description", models.TextField(blank=True)),
                ("asvs_reference", models.CharField(blank=True, max_length=64)),
                ("severity", models.CharField(choices=[("critical", "Critical"), ("high", "High"), ("medium", "Medium"), ("low", "Low")], default="medium", max_length=16)),
                ("status", models.CharField(choices=[("not_started", "Not started"), ("in_progress", "In progress"), ("passing", "Passing"), ("warning", "Warning"), ("blocked", "Blocked"), ("accepted_risk", "Accepted risk"), ("not_applicable", "Not applicable")], default="not_started", max_length=24)),
                ("evidence", models.JSONField(blank=True, default=dict)),
                ("owner", models.CharField(blank=True, max_length=120)),
                ("remediation_notes", models.TextField(blank=True)),
                ("due_at", models.DateField(blank=True, null=True)),
                ("last_reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("reviewed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="reviewed_security_controls", to="accounts.user")),
                ("tenant", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="security_control_assessments", to="tenants.tenant")),
            ],
            options={"ordering": ["scope", "category", "control_key"]},
        ),
        migrations.CreateModel(
            name="PrivacyPurposeRecord",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("key", models.SlugField(max_length=90)),
                ("name", models.CharField(max_length=180)),
                ("purpose", models.TextField()),
                ("data_categories", models.JSONField(blank=True, default=list)),
                ("data_subjects", models.JSONField(blank=True, default=list)),
                ("legal_basis", models.CharField(blank=True, max_length=160)),
                ("retention_days", models.PositiveIntegerField(default=365)),
                ("systems", models.JSONField(blank=True, default=list)),
                ("third_parties", models.JSONField(blank=True, default=list)),
                ("cross_border_transfer", models.BooleanField(default=False)),
                ("public_notice_required", models.BooleanField(default=True)),
                ("status", models.CharField(choices=[("draft", "Draft"), ("active", "Active"), ("needs_review", "Needs review"), ("retired", "Retired")], default="draft", max_length=24)),
                ("owner", models.CharField(blank=True, max_length=120)),
                ("last_reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("reviewed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="reviewed_privacy_purposes", to="accounts.user")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="privacy_purpose_records", to="tenants.tenant")),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.CreateModel(
            name="DataSubjectRequest",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("request_type", models.CharField(choices=[("access", "Access"), ("export", "Export"), ("correction", "Correction"), ("deletion", "Deletion"), ("deactivation", "Deactivation"), ("consent_withdrawal", "Consent withdrawal"), ("other", "Other")], max_length=32)),
                ("status", models.CharField(choices=[("received", "Received"), ("verifying", "Verifying identity"), ("in_progress", "In progress"), ("waiting_on_requester", "Waiting on requester"), ("completed", "Completed"), ("rejected", "Rejected"), ("cancelled", "Cancelled")], default="received", max_length=32)),
                ("requester_email_hash", models.CharField(db_index=True, max_length=128)),
                ("requester_email_normalized", models.EmailField(blank=True, max_length=254)),
                ("summary", models.TextField(blank=True)),
                ("verification_notes", models.TextField(blank=True)),
                ("response_notes", models.TextField(blank=True)),
                ("due_at", models.DateTimeField(blank=True, null=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("assigned_to", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="assigned_data_subject_requests", to="accounts.user")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_data_subject_requests", to="accounts.user")),
                ("subject_user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="data_subject_requests", to="accounts.user")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="data_subject_requests", to="tenants.tenant")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="SecurityIncident",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("incident_type", models.CharField(choices=[("security", "Security"), ("privacy", "Privacy"), ("availability", "Availability"), ("data_integrity", "Data integrity"), ("support_access", "Support access"), ("other", "Other")], default="security", max_length=32)),
                ("severity", models.CharField(choices=[("critical", "Critical"), ("high", "High"), ("medium", "Medium"), ("low", "Low")], default="medium", max_length=16)),
                ("status", models.CharField(choices=[("open", "Open"), ("triaged", "Triaged"), ("contained", "Contained"), ("monitoring", "Monitoring"), ("resolved", "Resolved"), ("false_positive", "False positive")], default="open", max_length=24)),
                ("title", models.CharField(max_length=220)),
                ("summary", models.TextField(blank=True)),
                ("impact", models.TextField(blank=True)),
                ("containment_notes", models.TextField(blank=True)),
                ("root_cause", models.TextField(blank=True)),
                ("breach_notification_required", models.BooleanField(default=False)),
                ("detected_at", models.DateTimeField(blank=True, null=True)),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("owner", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="owned_security_incidents", to="accounts.user")),
                ("reported_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="reported_security_incidents", to="accounts.user")),
                ("tenant", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="security_incidents", to="tenants.tenant")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddConstraint("securitycontrolassessment", models.UniqueConstraint(fields=("tenant", "scope", "control_key"), name="uniq_security_control_tenant_scope_key")),
        migrations.AddConstraint("privacypurposerecord", models.UniqueConstraint(fields=("tenant", "key"), name="uniq_privacy_purpose_tenant_key")),
        migrations.AddIndex("securitycontrolassessment", models.Index(fields=["scope", "status"], name="secctrl_scope_status_idx")),
        migrations.AddIndex("securitycontrolassessment", models.Index(fields=["category", "severity"], name="secctrl_cat_severity_idx")),
        migrations.AddIndex("privacypurposerecord", models.Index(fields=["tenant", "status"], name="privpurpose_tenant_status_idx")),
        migrations.AddIndex("datasubjectrequest", models.Index(fields=["tenant", "status"], name="dsr_tenant_status_idx")),
        migrations.AddIndex("datasubjectrequest", models.Index(fields=["request_type", "status"], name="dsr_type_status_idx")),
        migrations.AddIndex("datasubjectrequest", models.Index(fields=["due_at"], name="dsr_due_idx")),
        migrations.AddIndex("securityincident", models.Index(fields=["tenant", "status"], name="secincident_tenant_status_idx")),
        migrations.AddIndex("securityincident", models.Index(fields=["severity", "status"], name="secincident_sev_status_idx")),
    ]
