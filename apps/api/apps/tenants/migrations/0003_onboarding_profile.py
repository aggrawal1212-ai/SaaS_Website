# Generated for P11 Part 1 onboarding and tenant activation handoff.

import uuid
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0002_domain_launch_fields"),
    ]

    operations = [
        migrations.CreateModel(
            name="TenantOnboardingProfile",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("onboarding_mode", models.CharField(choices=[("platform_assisted", "Platform assisted"), ("self_service", "Self service"), ("demo", "Demo")], default="platform_assisted", max_length=32)),
                ("lifecycle_status", models.CharField(choices=[("draft", "Draft"), ("invited", "Invited"), ("setup_in_progress", "Setup in progress"), ("ready_for_handoff", "Ready for handoff"), ("activated", "Activated"), ("blocked", "Blocked")], default="setup_in_progress", max_length=32)),
                ("requested_by_name", models.CharField(blank=True, max_length=255)),
                ("requested_by_email", models.EmailField(blank=True, max_length=254)),
                ("requested_by_phone", models.CharField(blank=True, max_length=32)),
                ("primary_admin_email", models.EmailField(blank=True, max_length=254)),
                ("wizard_preset_key", models.CharField(default="state_university_complete", max_length=96)),
                ("design_preset_key", models.CharField(default="university_classic", max_length=96)),
                ("target_launch_date", models.DateField(blank=True, null=True)),
                ("activated_at", models.DateTimeField(blank=True, null=True)),
                ("last_handoff_at", models.DateTimeField(blank=True, null=True)),
                ("last_checklist_at", models.DateTimeField(blank=True, null=True)),
                ("checklist_snapshot", models.JSONField(blank=True, default=dict)),
                ("notes", models.TextField(blank=True)),
                ("tenant", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="onboarding_profile", to="tenants.tenant")),
            ],
        ),
        migrations.AddIndex(
            model_name="tenantonboardingprofile",
            index=models.Index(fields=["lifecycle_status"], name="tenant_onboard_lifecycle_idx"),
        ),
        migrations.AddIndex(
            model_name="tenantonboardingprofile",
            index=models.Index(fields=["onboarding_mode"], name="tenant_onboard_mode_idx"),
        ),
    ]
