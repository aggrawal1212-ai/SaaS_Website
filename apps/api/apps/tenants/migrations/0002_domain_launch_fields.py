# Generated for P8 Part 1 domain launch management.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="tenantdomain",
            name="verification_method",
            field=models.CharField(
                choices=[("dns_txt", "DNS TXT"), ("dns_cname", "DNS CNAME"), ("manual", "Manual review")],
                default="dns_txt",
                max_length=16,
            ),
        ),
        migrations.AddField(
            model_name="tenantdomain",
            name="verification_token",
            field=models.CharField(blank=True, db_index=True, max_length=128),
        ),
        migrations.AddField(
            model_name="tenantdomain",
            name="verification_attempts",
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            model_name="tenantdomain",
            name="last_checked_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="tenantdomain",
            name="verified_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="tenantdomain",
            name="failure_reason",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="tenantdomain",
            name="expected_cname_target",
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name="tenantdomain",
            name="ssl_status",
            field=models.CharField(
                choices=[
                    ("not_applicable", "Not applicable"),
                    ("pending", "Pending"),
                    ("provisioning", "Provisioning"),
                    ("active", "Active"),
                    ("failed", "Failed"),
                ],
                default="pending",
                max_length=24,
            ),
        ),
        migrations.AddField(
            model_name="tenantdomain",
            name="ssl_last_checked_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="tenantdomain",
            name="ssl_failure_reason",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="tenantdomain",
            name="redirect_mode",
            field=models.CharField(
                choices=[("none", "No redirect"), ("apex_to_www", "Apex to www"), ("www_to_apex", "www to apex")],
                default="none",
                max_length=24,
            ),
        ),
        migrations.AddField(
            model_name="tenantdomain",
            name="is_https_enforced",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="tenantdomain",
            name="provider_status",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddIndex(
            model_name="tenantdomain",
            index=models.Index(fields=["tenant", "domain_type"], name="tenantdomain_tenant_type_idx"),
        ),
        migrations.AddIndex(
            model_name="tenantdomain",
            index=models.Index(fields=["tenant", "is_primary"], name="tenantdomain_primary_idx"),
        ),
        migrations.AddIndex(
            model_name="tenantdomain",
            index=models.Index(fields=["verification_status"], name="tenantdomain_verify_idx"),
        ),
    ]
