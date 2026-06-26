# Generated for P7 Part 04 public download counters and derivative queue events.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("documents", "0003_document_lifecycle_governance"),
    ]

    operations = [
        migrations.AddField(
            model_name="fileasset",
            name="public_download_count",
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.AddField(
            model_name="fileasset",
            name="last_public_downloaded_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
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
                ],
                max_length=32,
            ),
        ),
    ]
