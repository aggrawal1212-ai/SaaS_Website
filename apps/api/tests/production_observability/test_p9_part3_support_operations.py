from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.audit.services import audit_category_for_action, audit_retention_policy_payload, audit_risk_for_action
from apps.observability.management.commands.p9_observability_check import p9_source_readiness_payload
from apps.observability.models import ErrorEvent, SupportAccessGrant, SupportNote
from apps.observability.services import platform_support_overview, support_tenant_detail
from apps.tenants.models import Tenant, TenantDomain
from tests.helpers import create_member


class P9Part3SupportOperationsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="Support University",
            slug="supportu",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        TenantDomain.objects.create(
            tenant=cls.tenant,
            domain="supportu.example.edu",
            domain_type=TenantDomain.DomainType.CUSTOM_DOMAIN,
            verification_status=TenantDomain.VerificationStatus.VERIFIED,
            ssl_status=TenantDomain.SSLStatus.ACTIVE,
            is_primary=True,
        )
        cls.tenant_admin = create_member(cls.tenant, "support-admin@example.com", "TENANT_ADMIN")
        cls.platform_user = User.objects.create_user(
            email="platform-support@example.com",
            password="test-pass-12345",
            full_name="Platform Support",
            is_platform_staff=True,
        )

    def test_source_readiness_knows_support_operations_files(self):
        payload = p9_source_readiness_payload()
        self.assertTrue(payload["summary"]["ready"])
        file_paths = {item["path"] for group in payload["groups"] if group["key"] == "files" for item in group["items"]}
        self.assertIn("apps/api/apps/observability/migrations/0003_support_operations.py", file_paths)
        self.assertIn("apps/web/src/app/dashboard/platform/support/platform-support-client.tsx", file_paths)

    def test_support_note_and_access_grant_are_audited(self):
        client = APIClient()
        client.force_authenticate(self.platform_user)

        note_response = client.post(
            f"/api/v1/platform/support/tenants/{self.tenant.slug}/notes/",
            {
                "title": "DNS handover pending",
                "body": "Registrar CNAME needs support follow-up.",
                "note_type": "domain",
                "priority": "high",
            },
            format="json",
        )
        self.assertEqual(note_response.status_code, 201)
        self.assertEqual(SupportNote.objects.filter(tenant=self.tenant).count(), 1)

        access_response = client.post(
            f"/api/v1/platform/support/tenants/{self.tenant.slug}/access-grants/",
            {
                "reason": "Investigate launch readiness blocker",
                "scope": "read_only_support",
                "status": "requested",
                "duration_hours": 4,
            },
            format="json",
        )
        self.assertEqual(access_response.status_code, 201)
        self.assertEqual(SupportAccessGrant.objects.filter(tenant=self.tenant).count(), 1)

        actions = set(AuditLog.objects.filter(tenant=self.tenant).values_list("action", flat=True))
        self.assertIn("support.note.created", actions)
        self.assertIn("support.access_grant.created", actions)
        self.assertEqual(audit_category_for_action("support.note.created")["key"], "support")
        self.assertEqual(audit_risk_for_action("support.access_grant.created"), "critical")

    def test_platform_support_overview_rolls_up_health_admins_notes_and_errors(self):
        SupportNote.objects.create(
            tenant=self.tenant,
            author_user=self.platform_user,
            title="Launch call scheduled",
            priority=SupportNote.Priority.CRITICAL,
            status=SupportNote.Status.OPEN,
        )
        ErrorEvent.objects.create(
            tenant=self.tenant,
            source=ErrorEvent.Source.API,
            severity=ErrorEvent.Severity.CRITICAL,
            status=ErrorEvent.Status.OPEN,
            exception_class="RuntimeError",
            message="Simulated launch error",
            fingerprint="support-fingerprint",
        )

        overview = platform_support_overview(limit=20)
        row = next(item for item in overview["tenants"] if item["tenant"]["slug"] == self.tenant.slug)
        self.assertEqual(row["support_notes"]["critical_open"], 1)
        self.assertEqual(row["recent_errors"]["open_critical"], 1)
        self.assertEqual(row["primary_domain"]["domain"], "supportu.example.edu")
        self.assertGreaterEqual(row["admins"]["active_admins"], 1)

        detail = support_tenant_detail(self.tenant)
        self.assertEqual(detail["tenant"]["slug"], self.tenant.slug)
        self.assertTrue(detail["recent_support_notes"])

    def test_platform_support_api_is_platform_staff_only(self):
        tenant_client = APIClient()
        tenant_client.force_authenticate(self.tenant_admin)
        denied = tenant_client.get("/api/v1/platform/support/tenants/")
        self.assertEqual(denied.status_code, 403)

        platform_client = APIClient()
        platform_client.force_authenticate(self.platform_user)
        allowed = platform_client.get("/api/v1/platform/support/tenants/")
        self.assertEqual(allowed.status_code, 200)
        self.assertIn("summary", allowed.data)

    @override_settings(AUDIT_LOG_RETENTION_DAYS=365, AUDIT_LOG_AUTOMATIC_DELETION_ENABLED=False)
    def test_audit_retention_policy_is_read_only_and_append_only(self):
        AuditLog.objects.create(tenant=self.tenant, actor_user=self.platform_user, action="support.note.created")
        payload = audit_retention_policy_payload(tenant=self.tenant)
        self.assertTrue(payload["policy"]["append_only"])
        self.assertFalse(payload["policy"]["automatic_deletion_enabled"])
        self.assertEqual(payload["counts"]["total_logs"], 1)

        client = APIClient()
        client.force_authenticate(self.tenant_admin)
        response = client.get("/api/v1/audit-logs/retention/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"]["slug"], self.tenant.slug)
