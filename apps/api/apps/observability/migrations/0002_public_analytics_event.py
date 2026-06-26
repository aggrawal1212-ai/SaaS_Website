# Generated for P9 Part 2 public analytics instrumentation.
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone
import uuid


class Migration(migrations.Migration):
    dependencies = [
        ("observability", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="PublicAnalyticsEvent",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("event_type", models.CharField(choices=[("page_view", "Page view"), ("notice_view", "Notice view"), ("document_view", "Document view"), ("document_download", "Document download"), ("search", "Search"), ("disclosure_view", "Disclosure view"), ("gallery_view", "Gallery view"), ("contact_view", "Contact view"), ("external_link_click", "External link click"), ("custom", "Custom")], db_index=True, max_length=32)),
                ("request_id", models.CharField(blank=True, db_index=True, max_length=64)),
                ("session_key", models.CharField(blank=True, db_index=True, max_length=96)),
                ("path", models.CharField(blank=True, max_length=512)),
                ("host", models.CharField(blank=True, max_length=255)),
                ("canonical_url", models.CharField(blank=True, max_length=1024)),
                ("referrer", models.CharField(blank=True, max_length=1024)),
                ("user_agent", models.TextField(blank=True)),
                ("ip_hash", models.CharField(blank=True, db_index=True, max_length=128)),
                ("source_type", models.CharField(blank=True, db_index=True, max_length=64)),
                ("source_id", models.UUIDField(blank=True, db_index=True, null=True)),
                ("source_slug", models.CharField(blank=True, max_length=160)),
                ("title", models.CharField(blank=True, max_length=255)),
                ("search_query", models.CharField(blank=True, db_index=True, max_length=160)),
                ("search_source_type", models.CharField(blank=True, max_length=64)),
                ("result_count", models.PositiveIntegerField(default=0)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("occurred_at", models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="public_analytics_events", to="tenants.tenant")),
            ],
            options={"ordering": ["-occurred_at", "-created_at"]},
        ),
        migrations.AddIndex(model_name="publicanalyticsevent", index=models.Index(fields=["tenant", "event_type", "occurred_at"], name="obs_pub_evt_type_time_idx")),
        migrations.AddIndex(model_name="publicanalyticsevent", index=models.Index(fields=["tenant", "source_type", "source_id"], name="obs_pub_evt_source_idx")),
        migrations.AddIndex(model_name="publicanalyticsevent", index=models.Index(fields=["tenant", "path", "occurred_at"], name="obs_pub_evt_path_time_idx")),
        migrations.AddIndex(model_name="publicanalyticsevent", index=models.Index(fields=["tenant", "search_query", "occurred_at"], name="obs_pub_evt_query_time_idx")),
    ]
