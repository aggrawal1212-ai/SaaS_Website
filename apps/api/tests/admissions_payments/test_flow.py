from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.academics.models import Program
from apps.accounts.models import User
from apps.admissions.models import AdmissionSession, Application, FeeHead
from apps.payments.models import PaymentOrder, Receipt
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "abc.heiplatform.local"


class AdmissionsPaymentsFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University", slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY, status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin@example.com", "TENANT_ADMIN")
        cls.program = Program.objects.create(
            tenant=cls.tenant, name="B.Sc. Physics", code="BSC-PHY"
        )

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def _enable(self, client, module_code):
        response = client.patch(
            f"/api/v1/tenant-modules/{module_code}/", {"is_enabled": True}, HTTP_HOST=HOST
        )
        self.assertEqual(response.status_code, 200)

    def test_admissions_endpoints_gated_by_module_flag(self):
        client = self._client()
        response = client.get("/api/v1/admissions/sessions/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 403)

        self._enable(client, "ADMISSIONS")
        response = client.get("/api/v1/admissions/sessions/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)

    def test_core_module_cannot_be_disabled(self):
        client = self._client()
        response = client.patch(
            "/api/v1/tenant-modules/UGC_DISCLOSURE/", {"is_enabled": False}, HTTP_HOST=HOST
        )
        self.assertEqual(response.status_code, 400)

    def test_full_fee_payment_flow_via_mock_gateway(self):
        client = self._client()
        self._enable(client, "ADMISSIONS")
        self._enable(client, "PAYMENTS")

        response = client.post(
            "/api/v1/payments/settings/",
            {"gateway_code": "mock", "config": {"webhook_secret": "s3cret"}, "is_enabled": True},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 201)

        session = AdmissionSession.objects.create(
            tenant=self.tenant, name="Admissions 2026", academic_year="2026-27",
            status=AdmissionSession.Status.OPEN,
        )
        fee_head = FeeHead.objects.create(
            tenant=self.tenant, code="APP_FEE", name="Application Fee", amount_paise=50000
        )
        applicant = User.objects.create_user(
            email="applicant@example.com", password="pass-12345", full_name="Applicant"
        )
        application = Application.objects.create(
            tenant=self.tenant, session=session, program=self.program,
            applicant_user=applicant, application_number="APP-0001",
        )

        response = client.post(
            f"/api/v1/admissions/applications/{application.id}/create-fee-order/",
            {"fee_head_id": str(fee_head.id)},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 201)
        gateway_order_id = response.data["gateway_order_id"]
        order_id = response.data["order_id"]

        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.FEE_PENDING)

        # Webhook with an invalid signature is recorded but ignored.
        response = APIClient().post(
            "/api/v1/payments/webhooks/mock/",
            {"gateway_order_id": gateway_order_id, "status": "paid", "signature": "wrong"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["signature_valid"])
        self.assertEqual(
            PaymentOrder.objects.get(pk=order_id).status, PaymentOrder.Status.PENDING
        )

        # Valid webhook marks the order paid and the application fee_paid.
        response = APIClient().post(
            "/api/v1/payments/webhooks/mock/",
            {
                "gateway_order_id": gateway_order_id,
                "gateway_payment_id": "pay_123",
                "status": "paid",
                "signature": "s3cret",
                "event_id": "evt_1",
            },
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["signature_valid"])

        order = PaymentOrder.objects.get(pk=order_id)
        self.assertEqual(order.status, PaymentOrder.Status.PAID)
        application.refresh_from_db()
        self.assertEqual(application.status, Application.Status.FEE_PAID)
        self.assertTrue(Receipt.objects.filter(order=order).exists())
