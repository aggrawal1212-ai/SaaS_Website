from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("documents", "0009_media_provider_billing_notifications"),
    ]

    operations = [
        migrations.AddField(
            model_name="directuploadsession",
            name="provider_event_completed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="directuploadsession",
            name="provider_event_payload",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name="directuploadsession",
            name="provider_event_reference",
            field=models.CharField(blank=True, max_length=200),
        ),
    ]
