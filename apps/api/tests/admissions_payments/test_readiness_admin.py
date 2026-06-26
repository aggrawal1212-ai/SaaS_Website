from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.academics.models import Program
from apps.accounts.models import User
from apps.admissions.models import AdmissionProgramOffering, AdmissionSession, Application, ApplicationForm, FeeHead
from apps.payments.models import PaymentOrder, TenantPaymentSettings
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"
HOST_B = "xyz.heiplatform.local"


class AdmissionsPaymentReadinessApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University", slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY, status=Tenant.Status.ACTIVE,
        )
        cls.other_tenant = Tenant.objects.create(
            name="XYZ College", slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE, status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin@example.com", "TENANT_ADMIN")
        cls.program = Program.objects.create(tenant=cls.tenant, name="B.Sc. Physics", code="BSC-PHY")
        cls.other_program = Program.objects.create(tenant=cls.other_tenant, name="B.Com", code="BCOM")
        cls.applicant = User.objects.create_user(email="applicant@example.com", password="pass-12345", full_name="Applicant")

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def _enable(self, client, module_code):
        response = client.patch(f"/api/v1/tenant-modules/{module_code}/", {"is_enabled": True}, format="json", HTTP_HOST=HOST_A)
        self.assertEqual(response.status_code, 200)

    def test_admissions_summary_reports_missing_steps_then_ready_baseline(self):
        client = self._client()
        self._enable(client, "ADMISSIONS")
        response = client.get("/api/v1/admissions/summary/", HTTP_HOST=HOST_A)
        self.assertEqual(response.status_code, 200)
        self.assertGreater(len(response.data["missing_steps"]), 0)

        session = AdmissionSession.objects.create(tenant=self.tenant, name="Admissions 2026", academic_year="2026-27", status=AdmissionSession.Status.OPEN)
        AdmissionProgramOffering.objects.create(tenant=self.tenant, session=session, program=self.program, seats=50)
        ApplicationForm.objects.create(tenant=self.tenant, session=session, name="UG Form", status=ApplicationForm.Status.ACTIVE)
        FeeHead.objects.create(tenant=self.tenant, code="APP_FEE", name="Application Fee", amount_paise=50000)

        response = client.get("/api/v1/admissions/summary/", HTTP_HOST=HOST_A)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["counts"]["open_sessions"], 1)
        self.assertEqual(response.data["counts"]["active_fee_heads"], 1)

    def test_cross_tenant_program_offering_is_rejected(self):
        client = self._client()
        self._enable(client, "ADMISSIONS")
        session = AdmissionSession.objects.create(tenant=self.tenant, name="Admissions 2026", academic_year="2026-27")
        response = client.post(
            "/api/v1/admissions/offerings/",
            {"session": str(session.id), "program": str(self.other_program.id), "seats": 10},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 400)

    def test_application_submit_and_mock_payment_simulation(self):
        client = self._client()
        self._enable(client, "ADMISSIONS")
        self._enable(client, "PAYMENTS")
        client.post(
            "/api/v1/payments/settings/",
            {"gateway_code": "mock", "config": {"webhook_secret": "local"}, "is_enabled": True},
            format="json",
            HTTP_HOST=HOST_A,
        )
        session = AdmissionSession.objects.create(tenant=self.tenant, name="Admissions 2026", academic_year="2026-27", status=AdmissionSession.Status.OPEN)
        AdmissionProgramOffering.objects.create(tenant=self.tenant, session=session, program=self.program, seats=50)
        fee_head = FeeHead.objects.create(tenant=self.tenant, code="APP_FEE", name="Application Fee", amount_paise=50000)
        application = Application.objects.create(
            tenant=self.tenant, session=session, program=self.program, applicant_user=self.applicant,
            application_number="APP-0001", form_data={"category": "General"},
        )

        response = client.post(f"/api/v1/admissions/applications/{application.id}/submit/", HTTP_HOST=HOST_A)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], Application.Status.SUBMITTED)

        response = client.post(
            f"/api/v1/admissions/applications/{application.id}/create-fee-order/",
            {"fee_head_id": str(fee_head.id)},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 201)
        order = PaymentOrder.objects.get(pk=response.data["order_id"])
        self.assertEqual(order.status, PaymentOrder.Status.PENDING)

        response = client.post(
            f"/api/v1/payments/orders/{order.id}/simulate-mock/",
            {"status": "paid"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], PaymentOrder.Status.PAID)
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.FEE_PAID)

    def test_payment_settings_false_string_is_false(self):
        client = self._client()
        self._enable(client, "PAYMENTS")
        response = client.post(
            "/api/v1/payments/settings/",
            {"gateway_code": "mock", "config": {"webhook_secret": "local"}, "is_enabled": "False"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 201)
        self.assertFalse(TenantPaymentSettings.objects.get(tenant=self.tenant, gateway_code="mock").is_enabled)
