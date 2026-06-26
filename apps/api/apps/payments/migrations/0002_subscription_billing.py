# Generated manually for P10 Part 1 subscription and manual billing foundation.

import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("payments", "0001_initial"),
        ("tenants", "0002_domain_launch_fields"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SubscriptionPlan",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("code", models.SlugField(max_length=64, unique=True)),
                ("name", models.CharField(max_length=120)),
                ("description", models.TextField(blank=True)),
                ("status", models.CharField(choices=[("active", "Active"), ("archived", "Archived")], default="active", max_length=16)),
                ("tier_order", models.PositiveIntegerField(default=0)),
                ("currency", models.CharField(default="INR", max_length=8)),
                ("monthly_price_paise", models.BigIntegerField(default=0)),
                ("annual_price_paise", models.BigIntegerField(default=0)),
                ("trial_days", models.PositiveIntegerField(default=0)),
                ("support_level", models.CharField(choices=[("community", "Community"), ("standard", "Standard"), ("priority", "Priority"), ("dedicated", "Dedicated")], default="standard", max_length=24)),
                ("is_public", models.BooleanField(default=True)),
                ("features", models.JSONField(blank=True, default=dict)),
                ("limits", models.JSONField(blank=True, default=dict)),
                ("metadata", models.JSONField(blank=True, default=dict)),
            ],
            options={"ordering": ["tier_order", "name"]},
        ),
        migrations.CreateModel(
            name="TenantSubscription",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("status", models.CharField(choices=[("trialing", "Trialing"), ("active", "Active"), ("grace", "Grace period"), ("suspended", "Suspended"), ("expired", "Expired"), ("cancelled", "Cancelled")], default="trialing", max_length=16)),
                ("billing_cycle", models.CharField(choices=[("manual", "Manual"), ("monthly", "Monthly"), ("annual", "Annual")], default="manual", max_length=16)),
                ("starts_at", models.DateTimeField(blank=True, null=True)),
                ("current_period_start", models.DateTimeField(blank=True, null=True)),
                ("current_period_end", models.DateTimeField(blank=True, null=True)),
                ("trial_ends_at", models.DateTimeField(blank=True, null=True)),
                ("grace_ends_at", models.DateTimeField(blank=True, null=True)),
                ("cancelled_at", models.DateTimeField(blank=True, null=True)),
                ("suspension_reason", models.TextField(blank=True)),
                ("manual_billing_notes", models.TextField(blank=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_subscriptions", to=settings.AUTH_USER_MODEL)),
                ("plan", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="tenant_subscriptions", to="payments.subscriptionplan")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="subscriptions", to="tenants.tenant")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="updated_subscriptions", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="PlanLimitOverride",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("limit_key", models.SlugField(max_length=80)),
                ("value", models.BigIntegerField(blank=True, help_text="Null means unlimited for this limit.", null=True)),
                ("reason", models.TextField(blank=True)),
                ("expires_at", models.DateTimeField(blank=True, null=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="plan_limit_overrides", to="tenants.tenant")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="updated_plan_limit_overrides", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["limit_key"]},
        ),
        migrations.CreateModel(
            name="SubscriptionInvoice",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("invoice_number", models.CharField(max_length=80)),
                ("status", models.CharField(choices=[("draft", "Draft"), ("issued", "Issued"), ("paid", "Paid"), ("overdue", "Overdue"), ("void", "Void"), ("cancelled", "Cancelled")], default="draft", max_length=16)),
                ("amount_paise", models.BigIntegerField(default=0)),
                ("currency", models.CharField(default="INR", max_length=8)),
                ("issued_on", models.DateField(blank=True, null=True)),
                ("due_on", models.DateField(blank=True, null=True)),
                ("paid_at", models.DateTimeField(blank=True, null=True)),
                ("notes", models.TextField(blank=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_subscription_invoices", to=settings.AUTH_USER_MODEL)),
                ("subscription", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="invoices", to="payments.tenantsubscription")),
                ("tenant", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="subscription_invoices", to="tenants.tenant")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="updated_subscription_invoices", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-issued_on", "-created_at"]},
        ),
        migrations.AddIndex(model_name="subscriptionplan", index=models.Index(fields=["status", "is_public"], name="subplan_status_public_idx")),
        migrations.AddIndex(model_name="subscriptionplan", index=models.Index(fields=["tier_order"], name="subplan_tier_order_idx")),
        migrations.AddIndex(model_name="tenantsubscription", index=models.Index(fields=["tenant", "status"], name="tenantsub_tenant_status_idx")),
        migrations.AddIndex(model_name="tenantsubscription", index=models.Index(fields=["current_period_end"], name="tenantsub_period_end_idx")),
        migrations.AddConstraint(model_name="planlimitoverride", constraint=models.UniqueConstraint(fields=("tenant", "limit_key"), name="uniq_tenant_plan_limit_override")),
        migrations.AddIndex(model_name="planlimitoverride", index=models.Index(fields=["tenant", "limit_key"], name="planlimit_tenant_key_idx")),
        migrations.AddConstraint(model_name="subscriptioninvoice", constraint=models.UniqueConstraint(fields=("tenant", "invoice_number"), name="uniq_tenant_subscription_invoice")),
        migrations.AddIndex(model_name="subscriptioninvoice", index=models.Index(fields=["tenant", "status"], name="subinvoice_tenant_status_idx")),
        migrations.AddIndex(model_name="subscriptioninvoice", index=models.Index(fields=["due_on"], name="subinvoice_due_on_idx")),
    ]
