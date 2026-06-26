# Generated for P7 Part 05 derivative lifecycle events.
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("documents", "0004_asset_public_download_derivative_events"),
    ]

    operations = [
        migrations.AlterField(
            model_name="documentlifecycleevent",
            name="event_type",
            field=models.CharField(
                choices=[
                    ("uploaded", "Uploaded"),
                    ("updated", "Updated"),
                    ("visibility_changed", "Visibility changed"),
                    ("file_replaced", "File replaced"),
                    ("review_due", "Review due"),
                    ("expired", "Expired"),
                    ("archived", "Archived"),
                    ("downloaded", "Downloaded"),
                    ("public_downloaded", "Public downloaded"),
                    ("derivatives_queued", "Derivatives queued"),
                    ("derivatives_generated", "Derivatives generated"),
                    ("derivatives_failed", "Derivatives failed"),
                    ("derivatives_cleaned", "Derivatives cleaned"),
                    ("metadata_repaired", "Metadata repaired"),
                ],
                max_length=32,
            ),
        ),
    ]
