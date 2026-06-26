import io
import json

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.disclosures.catalog import DISCLOSURE_ITEMS
from apps.disclosures.models import TenantDisclosureItem
from apps.disclosures.services import checklist_reconciliation_plan, reconcile_tenant_checklist
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"
HOST_B = "xyz.heiplatform.local"


class ComplianceChecklistReconciliationDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.tenant_b = Tenant.objects.create(
            name="XYZ College",
            slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "admin-p6@example.com", "TENANT_ADMIN")
        cls.officer = create_member(cls.tenant, "officer-p6@example.com", "DISCLOSURE_OFFICER")
        cls.viewer_b = create_member(cls.tenant_b, "viewer-p6-b@example.com", "DISCLOSURE_OFFICER")
        cls.content_editor = create_member(cls.tenant, "content-editor-p6@example.com", "CONTENT_EDITOR")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def _delete_item(self, code, tenant=None):
        TenantDisclosureItem.objects.get(tenant=tenant or self.tenant, definition__code=code).delete()

    def test_reconciliation_plan_is_read_only(self):
        self._delete_item("UGC-A-01")
        before = TenantDisclosureItem.objects.for_tenant(self.tenant).count()

        plan = checklist_reconciliation_plan(self.tenant)

        self.assertFalse(plan["is_complete"])
        self.assertEqual(plan["missing_items_count"], 1)
        self.assertEqual(plan["missing_item_codes"], ["UGC-A-01"])
        self.assertEqual(TenantDisclosureItem.objects.for_tenant(self.tenant).count(), before)

    def test_dashboard_reports_missing_rows_without_repairing_them(self):
        self._delete_item("UGC-A-02")
        before = TenantDisclosureItem.objects.for_tenant(self.tenant).count()

        response = self._client(self.admin).get("/api/v1/disclosures/dashboard/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["reconciliation"]["missing_items_count"], 1)
        self.assertIn("UGC-A-02", response.data["reconciliation"]["tenant_missing_item_codes"])
        self.assertTrue(response.data["reconciliation"]["can_reconcile"])
        card_keys = {card["key"] for card in response.data["cards"]}
        self.assertIn("checklist_missing_items", card_keys)
        self.assertEqual(TenantDisclosureItem.objects.for_tenant(self.tenant).count(), before)

    def test_get_reconcile_endpoint_previews_without_writing(self):
        self._delete_item("UGC-A-03")
        before = TenantDisclosureItem.objects.for_tenant(self.tenant).count()

        response = self._client(self.admin).get(
            "/api/v1/disclosures/checklist/reconcile/",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["missing_items_count"], 1)
        self.assertEqual(response.data["missing_item_codes"], ["UGC-A-03"])
        self.assertEqual(TenantDisclosureItem.objects.for_tenant(self.tenant).count(), before)

    def test_post_reconcile_repairs_only_current_tenant_and_audits(self):
        self._delete_item("UGC-A-04", tenant=self.tenant)
        self._delete_item("UGC-A-04", tenant=self.tenant_b)

        response = self._client(self.admin).post(
            "/api/v1/disclosures/checklist/reconcile/",
            {},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["dry_run"])
        self.assertEqual(response.data["created_items_count"], 1)
        self.assertEqual(response.data["created_item_codes"], ["UGC-A-04"])
        self.assertTrue(
            TenantDisclosureItem.objects.filter(tenant=self.tenant, definition__code="UGC-A-04").exists()
        )
        self.assertFalse(
            TenantDisclosureItem.objects.filter(tenant=self.tenant_b, definition__code="UGC-A-04").exists()
        )
        self.assertTrue(
            AuditLog.objects.filter(tenant=self.tenant, action="disclosure.checklist_reconciled").exists()
        )

    def test_post_reconcile_dry_run_does_not_write(self):
        self._delete_item("UGC-A-05")
        before = TenantDisclosureItem.objects.for_tenant(self.tenant).count()

        response = self._client(self.admin).post(
            "/api/v1/disclosures/checklist/reconcile/",
            {"dry_run": True},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["dry_run"])
        self.assertEqual(response.data["created_items_count"], 0)
        self.assertEqual(TenantDisclosureItem.objects.for_tenant(self.tenant).count(), before)

    def test_reconcile_requires_edit_permission(self):
        self._delete_item("UGC-A-06")
        response = self._client(self.content_editor).post(
            "/api/v1/disclosures/checklist/reconcile/",
            {},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(
            TenantDisclosureItem.objects.filter(tenant=self.tenant, definition__code="UGC-A-06").exists()
        )


    def test_reconcile_management_command_is_dry_run_by_default(self):
        self._delete_item("UGC-A-08")
        output = io.StringIO()

        call_command(
            "reconcile_disclosure_checklist",
            "--tenant",
            "abc",
            "--format",
            "json",
            stdout=output,
        )

        payload = json.loads(output.getvalue())
        self.assertTrue(payload["dry_run"])
        self.assertEqual(payload["before"]["missing_item_codes"], ["UGC-A-08"])
        self.assertFalse(
            TenantDisclosureItem.objects.filter(tenant=self.tenant, definition__code="UGC-A-08").exists()
        )

    def test_reconcile_management_command_apply_repairs_rows(self):
        self._delete_item("UGC-A-09")
        output = io.StringIO()

        call_command(
            "reconcile_disclosure_checklist",
            "--tenant",
            "abc",
            "--apply",
            "--format",
            "json",
            stdout=output,
        )

        payload = json.loads(output.getvalue())
        self.assertFalse(payload["dry_run"])
        self.assertEqual(payload["created_item_codes"], ["UGC-A-09"])
        self.assertTrue(
            TenantDisclosureItem.objects.filter(tenant=self.tenant, definition__code="UGC-A-09").exists()
        )

    def test_reconcile_management_command_can_fail_on_missing_in_dry_run(self):
        self._delete_item("UGC-B-01")

        with self.assertRaises(CommandError):
            call_command(
                "reconcile_disclosure_checklist",
                "--tenant",
                "abc",
                "--fail-on-missing",
                stdout=io.StringIO(),
            )

    def test_service_reconcile_is_idempotent(self):
        self._delete_item("UGC-A-07")

        first = reconcile_tenant_checklist(self.tenant, actor=self.admin)
        second = reconcile_tenant_checklist(self.tenant, actor=self.admin)

        self.assertEqual(first["created_item_codes"], ["UGC-A-07"])
        self.assertEqual(second["created_item_codes"], [])
        self.assertEqual(TenantDisclosureItem.objects.for_tenant(self.tenant).count(), len(DISCLOSURE_ITEMS))
