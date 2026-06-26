from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.services import audit_category_for_action, audit_risk_for_action
from apps.documents.models import FileAsset
from apps.payments.management.commands.p10_billing_check import p10_billing_check_payload, p10_source_readiness_payload
from apps.payments.models import PlanLimitOverride, SubscriptionInvoice, SubscriptionPlan, TenantSubscription
from apps.payments.services import check_plan_limit, seed_subscription_plans, tenant_billing_overview
from apps.public_site.models import PublicPage
from apps.tenants.models import Tenant, TenantDomain
from tests.helpers import create_member


class P10Part1BillingFoundationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="Billing University",
            slug="billingu",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        TenantDomain.objects.create(
            tenant=cls.tenant,
            domain="billingu.example.edu",
            domain_type=TenantDomain.DomainType.CUSTOM_DOMAIN,
            verification_status=TenantDomain.VerificationStatus.VERIFIED,
            ssl_status=TenantDomain.SSLStatus.ACTIVE,
            is_primary=True,
        )
        cls.tenant_admin = create_member(cls.tenant, "billing-admin@example.com", "TENANT_ADMIN")
        cls.platform_user = User.objects.create_user(
            email="platform-billing@example.com",
            password="test-pass-12345",
            full_name="Platform Billing",
            is_platform_staff=True,
        )

    def test_source_readiness_knows_p10_part1_files(self):
        payload = p10_source_readiness_payload()
        self.assertTrue(payload["summary"]["ready"])
        file_paths = {item["path"] for group in payload["groups"] if group["key"] == "files" for item in group["items"]}
        self.assertIn("apps/api/apps/payments/subscription_catalog.py", file_paths)
        self.assertIn("apps/api/apps/payments/migrations/0002_subscription_billing.py", file_paths)
        closeout = p10_billing_check_payload(source_only=True)
        self.assertEqual(closeout["part"], "P10 Part 1")

    def test_default_subscription_plans_are_seeded_idempotently(self):
        seed_subscription_plans()
        seed_subscription_plans()
        self.assertTrue(SubscriptionPlan.objects.filter(code="starter", status=SubscriptionPlan.Status.ACTIVE).exists())
        self.assertTrue(SubscriptionPlan.objects.filter(code="professional").exists())
        self.assertTrue(SubscriptionPlan.objects.filter(code="enterprise").exists())
        self.assertEqual(SubscriptionPlan.objects.filter(code="starter").count(), 1)

    def test_tenant_billing_overview_reports_usage_and_soft_limit_status(self):
        plan = SubscriptionPlan.objects.get(code="starter")
        TenantSubscription.objects.create(tenant=self.tenant, plan=plan, status=TenantSubscription.Status.ACTIVE)
        for index in range(3):
            PublicPage.objects.create(tenant=self.tenant, slug=f"page-{index}", title=f"Page {index}")
        FileAsset.objects.create(
            tenant=self.tenant,
            uploaded_by=self.tenant_admin,
            original_filename="prospectus.pdf",
            size_bytes=1024,
            visibility=FileAsset.Visibility.PUBLIC,
        )

        overview = tenant_billing_overview(self.tenant)

        self.assertEqual(overview["tenant"]["slug"], self.tenant.slug)
        self.assertEqual(overview["plan"]["code"], "starter")
        self.assertEqual(overview["limits"]["usage"]["public_pages"], 3)
        self.assertEqual(overview["limits"]["usage"]["public_documents"], 1)
        self.assertEqual(check_plan_limit(self.tenant, "public_pages", additional_usage=1)["allowed"], True)

    def test_platform_can_assign_subscription_create_invoice_and_override_limits(self):
        client = APIClient()
        client.force_authenticate(self.platform_user)

        assign_response = client.post(
            f"/api/v1/platform/billing/tenants/{self.tenant.slug}/subscriptions/",
            {"plan_code": "starter", "status": "active", "billing_cycle": "manual", "manual_billing_notes": "Pilot institution."},
            format="json",
        )
        self.assertEqual(assign_response.status_code, 201)
        self.assertEqual(TenantSubscription.objects.filter(tenant=self.tenant).count(), 1)

        invoice_response = client.post(
            f"/api/v1/platform/billing/tenants/{self.tenant.slug}/invoices/",
            {"invoice_number": "INV-BILLINGU-001", "status": "issued", "amount_paise": 150000, "due_on": "2026-07-15"},
            format="json",
        )
        self.assertEqual(invoice_response.status_code, 201)
        self.assertEqual(SubscriptionInvoice.objects.filter(tenant=self.tenant).count(), 1)

        override_response = client.post(
            f"/api/v1/platform/billing/tenants/{self.tenant.slug}/limit-overrides/",
            {"limit_key": "custom_domains", "value": 2, "reason": "Pilot domain migration."},
            format="json",
        )
        self.assertEqual(override_response.status_code, 201)
        self.assertEqual(PlanLimitOverride.objects.get(tenant=self.tenant, limit_key="custom_domains").value, 2)

        actions = set(AuditLog.objects.filter(tenant=self.tenant).values_list("action", flat=True))
        self.assertIn("billing.subscription.assigned", actions)
        self.assertIn("billing.invoice.created", actions)
        self.assertIn("billing.limit_override.upserted", actions)
        self.assertEqual(audit_category_for_action("billing.subscription.assigned")["key"], "billing")
        self.assertEqual(audit_risk_for_action("billing.subscription.assigned"), "critical")

    def test_billing_apis_are_scoped_to_tenant_or_platform_staff(self):
        plan = SubscriptionPlan.objects.get(code="starter")
        TenantSubscription.objects.create(tenant=self.tenant, plan=plan, status=TenantSubscription.Status.ACTIVE)

        tenant_client = APIClient()
        tenant_client.force_authenticate(self.tenant_admin)
        summary = tenant_client.get("/api/v1/billing/summary/")
        self.assertEqual(summary.status_code, 200)
        self.assertEqual(summary.data["tenant"]["slug"], self.tenant.slug)

        denied = tenant_client.get("/api/v1/platform/billing/tenants/")
        self.assertEqual(denied.status_code, 403)

        platform_client = APIClient()
        platform_client.force_authenticate(self.platform_user)
        allowed = platform_client.get("/api/v1/platform/billing/tenants/")
        self.assertEqual(allowed.status_code, 200)
        self.assertIn("summary", allowed.data)

    def test_over_limit_is_visible_but_does_not_delete_data(self):
        plan = SubscriptionPlan.objects.get(code="starter")
        TenantSubscription.objects.create(tenant=self.tenant, plan=plan, status=TenantSubscription.Status.ACTIVE)
        PlanLimitOverride.objects.create(tenant=self.tenant, limit_key="public_pages", value=1)
        PublicPage.objects.create(tenant=self.tenant, slug="one", title="One")
        PublicPage.objects.create(tenant=self.tenant, slug="two", title="Two")

        overview = tenant_billing_overview(self.tenant)

        public_page_limit = next(item for item in overview["limits"]["limits"] if item["key"] == "public_pages")
        self.assertEqual(public_page_limit["status"], "over_limit")
        self.assertEqual(PublicPage.objects.filter(tenant=self.tenant).count(), 2)
        self.assertFalse(check_plan_limit(self.tenant, "public_pages", additional_usage=1)["allowed"])
