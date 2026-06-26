# Generated for L8 Part 2 richer institution-type sample coverage.

from django.db import migrations, models


INSTITUTION_TYPE_CHOICES = [
    ("university", "University"),
    ("college", "College"),
    ("autonomous_college", "Autonomous College"),
    ("affiliated_college", "Affiliated College"),
    ("deemed_university", "Deemed University"),
    ("private_university", "Private University"),
    ("research_institute", "Research Institute"),
    ("other", "Other"),
]


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0006_onboarding_feature_access_code"),
    ]

    operations = [
        migrations.AlterField(
            model_name="tenant",
            name="institution_type",
            field=models.CharField(choices=INSTITUTION_TYPE_CHOICES, max_length=32),
        ),
        migrations.AlterField(
            model_name="tenantactivationrequest",
            name="institution_type",
            field=models.CharField(choices=INSTITUTION_TYPE_CHOICES, default="college", max_length=32),
        ),
    ]
