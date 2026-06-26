from django.test import TestCase, override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.security.models import DataSubjectRequest, PrivacyPurposeRecord, SecurityIncident
from apps.security.services import (
    configuration_security_report,
    create_data_subject_request,
    create_security_incident,
    hash_identifier,
    seed_privacy_purposes,
    seed_security_controls,
    tenant_security_privacy_overview,
)
from apps.tenants.models import Tenant


class P10Part2SecurityPrivacyTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(
            name="Security Test University",
            slug="security-test",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        self.user = User.objects.create_user(email="admin@example.com", password="pass", full_name="Admin")

    def test_seed_controls_and_privacy_purposes(self):
        platform_controls = seed_security_controls(actor=self.user)
        tenant_controls = seed_security_controls(tenant=self.tenant, actor=self.user)
        purposes = seed_privacy_purposes(tenant=self.tenant, actor=self.user)
        self.assertGreaterEqual(len(platform_controls), 6)
        self.assertEqual(len(platform_controls), seed_security_controls(actor=self.user).__len__())
        self.assertGreaterEqual(len(tenant_controls), 6)
        self.assertGreaterEqual(len(purposes), 3)
        self.assertTrue(PrivacyPurposeRecord.objects.filter(tenant=self.tenant, status=PrivacyPurposeRecord.Status.ACTIVE).exists())

    def test_data_subject_request_hashes_email_by_default(self):
        request = create_data_subject_request(
            tenant=self.tenant,
            actor=self.user,
            data={"request_type": "access", "requester_email": "Student@Example.com", "summary": "Export request"},
        )
        self.assertEqual(request.requester_email_normalized, "")
        self.assertEqual(request.requester_email_hash, hash_identifier("student@example.com"))
        self.assertGreater(request.due_at, timezone.now())

    def test_security_incident_blocks_tenant_overview(self):
        seed_security_controls(tenant=self.tenant, actor=self.user)
        seed_privacy_purposes(tenant=self.tenant, actor=self.user)
        create_security_incident(
            tenant=self.tenant,
            actor=self.user,
            data={"title": "Possible data exposure", "severity": SecurityIncident.Severity.HIGH},
        )
        overview = tenant_security_privacy_overview(tenant=self.tenant)
        self.assertEqual(overview["status"], "blocked")
        self.assertTrue(any("incidents" in item for item in overview["blockers"]))

    @override_settings(
        DEBUG=False,
        SECRET_KEY="production-like-secret-value-with-length",
        ALLOWED_HOSTS=["api.example.edu"],
        CORS_ALLOWED_ORIGINS=["https://app.example.edu"],
        SECURE_SSL_REDIRECT=True,
        SECURE_HSTS_SECONDS=31536000,
        SESSION_COOKIE_SECURE=True,
        CSRF_COOKIE_SECURE=True,
        SECURITY_HEADERS_ENABLED=True,
        SECURITY_CONTENT_SECURITY_POLICY="default-src 'self'",
        PUBLIC_ANALYTICS_IP_HASH_SALT="analytics-salt",
        PRIVACY_IDENTIFIER_HASH_SALT="privacy-salt",
    )
    def test_configuration_report_can_be_release_ready(self):
        report = configuration_security_report()
        self.assertTrue(report["ready"])
        self.assertEqual(report["blockers"], [])
        self.assertGreaterEqual(report["score"], 90)

    def test_open_privacy_request_blocks_when_overdue(self):
        obj = DataSubjectRequest.objects.create(
            tenant=self.tenant,
            request_type=DataSubjectRequest.RequestType.ACCESS,
            status=DataSubjectRequest.Status.IN_PROGRESS,
            requester_email_hash=hash_identifier("student@example.com"),
            due_at=timezone.now() - timezone.timedelta(days=1),
            created_by=self.user,
        )
        seed_security_controls(tenant=self.tenant, actor=self.user)
        seed_privacy_purposes(tenant=self.tenant, actor=self.user)
        overview = tenant_security_privacy_overview(tenant=self.tenant)
        self.assertIn("Overdue privacy requests exist.", overview["blockers"])
        self.assertEqual(obj.requester_email_normalized, "")
