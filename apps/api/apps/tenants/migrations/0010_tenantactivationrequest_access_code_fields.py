# Generated in L8 Part 29 to align TenantActivationRequest with source models.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0009_align_institution_type_max_length"),
    ]

    operations = [
        migrations.AddField(
            model_name="tenantactivationrequest",
            name="login_access_code_hash",
            field=models.CharField(blank=True, max_length=256),
        ),
        migrations.AddField(
            model_name="tenantactivationrequest",
            name="login_access_code_required",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="tenantactivationrequest",
            name="selected_feature_codes",
            field=models.JSONField(blank=True, default=list),
        ),
    ]
