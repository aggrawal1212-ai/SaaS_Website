# Generated in L8 Part 22 to align tenant model field lengths with source models.

from django.db import migrations, models


INSTITUTION_TYPE_CHOICES = [
    ("research_institute", "Research Institute"),
    ("central_university", "Central University"),
    ("state_university", "State University"),
    ("affiliating_university", "Affiliating University"),
    ("non_affiliating_university", "Non-affiliating University"),
    ("deemed_university", "Deemed University"),
    ("government_college", "Government College"),
    ("autonomous_college", "Autonomous College"),
    ("private_college", "Private College"),
    ("university", "University (legacy state university alias)"),
    ("college", "College (legacy government college alias)"),
    ("affiliated_college", "Affiliated College (legacy alias)"),
    ("private_university", "Private University (legacy non-affiliating alias)"),
    ("other", "Other (legacy fallback)"),
]


class Migration(migrations.Migration):

    dependencies = [
        ("tenants", "0008_hierarchy_institution_type_choices"),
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
