# Generated for L6 Part 1 institution feature access and login code foundation.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0005_alter_tenantdomain_domain_type"),
    ]

    operations = [
        migrations.AddField(
            model_name="tenantonboardingprofile",
            name="selected_feature_codes",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name="tenantonboardingprofile",
            name="login_access_code_required",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="tenantonboardingprofile",
            name="login_access_code_hash",
            field=models.CharField(blank=True, max_length=256),
        ),
    ]
