# Generated for P11 Part 3 self-service activation request intake.

import uuid
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0003_onboarding_profile"),
    ]

    operations = [
        migrations.CreateModel(
            name="TenantActivationRequest",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("public_reference", models.CharField(db_index=True, max_length=32, unique=True)),
                ("status", models.CharField(choices=[("submitted", "Submitted"), ("needs_review", "Needs review"), ("shortlisted", "Shortlisted"), ("approved", "Approved"), ("rejected", "Rejected"), ("duplicate", "Duplicate"), ("spam", "Spam"), ("converted", "Converted")], default="submitted", max_length=24)),
                ("priority", models.CharField(choices=[("low", "Low"), ("normal", "Normal"), ("high", "High"), ("urgent", "Urgent")], default="normal", max_length=16)),
                ("source_channel", models.CharField(choices=[("self_service", "Self service"), ("platform", "Platform"), ("partner", "Partner"), ("referral", "Referral")], default="self_service", max_length=32)),
                ("institution_name", models.CharField(max_length=255)),
                ("institution_type", models.CharField(choices=[("university", "University"), ("college", "College"), ("autonomous_college", "Autonomous College"), ("affiliated_college", "Affiliated College"), ("deemed_university", "Deemed University"), ("private_university", "Private University"), ("other", "Other")], default="college", max_length=32)),
                ("preferred_slug", models.SlugField(blank=True, max_length=100)),
                ("website_url", models.URLField(blank=True)),
                ("city", models.CharField(blank=True, max_length=100)),
                ("state", models.CharField(blank=True, max_length=100)),
                ("country", models.CharField(default="India", max_length=64)),
                ("contact_name", models.CharField(max_length=255)),
                ("contact_designation", models.CharField(blank=True, max_length=120)),
                ("contact_email", models.EmailField(max_length=254)),
                ("contact_email_hash", models.CharField(db_index=True, max_length=128)),
                ("contact_phone", models.CharField(blank=True, max_length=32)),
                ("requested_plan_code", models.CharField(blank=True, max_length=64)),
                ("onboarding_mode", models.CharField(choices=[("platform_assisted", "Platform assisted"), ("self_service", "Self service"), ("demo", "Demo")], default="self_service", max_length=32)),
                ("wizard_preset_key", models.CharField(default="state_university_complete", max_length=96)),
                ("design_preset_key", models.CharField(default="university_classic", max_length=96)),
                ("target_launch_date", models.DateField(blank=True, null=True)),
                ("message", models.TextField(blank=True)),
                ("consent_contact", models.BooleanField(default=False)),
                ("consent_terms", models.BooleanField(default=False)),
                ("honeypot", models.CharField(blank=True, max_length=255)),
                ("requester_ip_hash", models.CharField(blank=True, db_index=True, max_length=128)),
                ("user_agent_hash", models.CharField(blank=True, db_index=True, max_length=128)),
                ("status_lookup_token_hash", models.CharField(db_index=True, max_length=128)),
                ("review_notes", models.TextField(blank=True)),
                ("platform_notes", models.TextField(blank=True)),
                ("reviewed_by_email", models.EmailField(blank=True, max_length=254)),
                ("reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("converted_at", models.DateTimeField(blank=True, null=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("converted_tenant", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="activation_requests", to="tenants.tenant")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddIndex(
            model_name="tenantactivationrequest",
            index=models.Index(fields=["status", "created_at"], name="tenant_activation_status_idx"),
        ),
        migrations.AddIndex(
            model_name="tenantactivationrequest",
            index=models.Index(fields=["preferred_slug"], name="tenant_activation_slug_idx"),
        ),
        migrations.AddIndex(
            model_name="tenantactivationrequest",
            index=models.Index(fields=["contact_email_hash", "status"], name="tenant_activation_email_idx"),
        ),
    ]
