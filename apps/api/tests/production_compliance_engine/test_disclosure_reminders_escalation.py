import io
import json
from datetime import timedelta

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import TenantUserMembership
from apps.audit.models import AuditLog
from apps.disclosures.models import TenantDisclosureItem
from apps.disclosures.services import compliance_reminder_report, ensure_checklist
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"
HOST_B = "xyz.heiplatform.local"


class DisclosureReminderEscalationTests(TestCase):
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
        cls.admin = create_member(cls.tenant, "admin-p6-reminders@example.com", "TENANT_ADMIN")
        cls.owner = create_member(cls.tenant, "owner-p6-reminders@example.com", "DISCLOSURE_OFFICER")
        cls.reviewer = create_member(cls.tenant, "reviewer-p6-reminders@example.com", "DISCLOSURE_APPROVER")
        cls.officer = create_member(cls.tenant, "officer-p6-reminders@example.com", "DISCLOSURE_OFFICER")
        cls.other_owner = create_member(cls.tenant_b, "owner-p6-reminders-other@example.com", "DISCLOSURE_OFFICER")
        ensure_checklist(cls.tenant)
        ensure_checklist(cls.tenant_b)

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user=user)
        return client

    def _membership(self, user, tenant=None):
        return TenantUserMembership.objects.get(user=user, tenant=tenant or self.tenant)

    def _item(self, code="UGC-A-01", tenant=None):
        return TenantDisclosureItem.objects.get(tenant=tenant or self.tenant, definition__code=code)

    def test_get_reminders_classifies_owner_due_soon_overdue_and_escalations(self):
        now = timezone.now()
        owner_membership = self._membership(self.owner)
        due_soon = self._item("UGC-A-01")
        due_soon.assigned_owner_membership = owner_membership
        due_soon.owner_due_at = now + timedelta(days=2)
        due_soon.status = TenantDisclosureItem.Status.DRAFT
        due_soon.save(update_fields=["assigned_owner_membership", "owner_due_at", "status", "updated_at"])

        overdue = self._item("UGC-A-02")
        overdue.assigned_owner_membership = owner_membership
        overdue.owner_due_at = now - timedelta(days=5)
        overdue.status = TenantDisclosureItem.Status.CHANGES_REQUESTED
        overdue.priority = TenantDisclosureItem.Priority.CRITICAL
        overdue.save(update_fields=["assigned_owner_membership", "owner_due_at", "status", "priority", "updated_at"])

        response = self._client(self.admin).get("/api/v1/disclosures/reminders/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["dry_run"])
        self.assertFalse(response.data["email_delivery_enabled"])
        self.assertEqual(response.data["transport"], "audit_only")
        self.assertEqual(response.data["summary"]["owner_due_soon"], 1)
        self.assertEqual(response.data["summary"]["owner_overdue"], 1)
        self.assertGreaterEqual(response.data["summary"]["total_escalations"], 1)
        due_soon_codes = {row["code"] for row in response.data["buckets"]["owner_due_soon"]}
        overdue_codes = {row["code"] for row in response.data["buckets"]["owner_overdue"]}
        self.assertIn("UGC-A-01", due_soon_codes)
        self.assertIn("UGC-A-02", overdue_codes)
        escalation_codes = {row["code"] for row in response.data["escalations"]}
        self.assertIn("UGC-A-02", escalation_codes)

    def test_reminder_report_is_tenant_scoped(self):
        item_a = self._item("UGC-A-03")
        item_b = self._item("UGC-A-03", tenant=self.tenant_b)
        item_a.assigned_owner_membership = self._membership(self.owner)
        item_a.owner_due_at = timezone.now() - timedelta(days=4)
        item_a.status = TenantDisclosureItem.Status.DRAFT
        item_a.save(update_fields=["assigned_owner_membership", "owner_due_at", "status", "updated_at"])
        item_b.assigned_owner_membership = self._membership(self.other_owner, tenant=self.tenant_b)
        item_b.owner_due_at = timezone.now() - timedelta(days=4)
        item_b.status = TenantDisclosureItem.Status.DRAFT
        item_b.save(update_fields=["assigned_owner_membership", "owner_due_at", "status", "updated_at"])

        response = self._client(self.admin).get("/api/v1/disclosures/reminders/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        rows = response.data["buckets"]["owner_overdue"]
        self.assertEqual([row["code"] for row in rows], ["UGC-A-03"])
        self.assertEqual(rows[0]["recipient"]["email"], self.owner.email)

    def test_under_review_without_reviewer_is_escalated(self):
        item = self._item("UGC-A-04")
        item.status = TenantDisclosureItem.Status.UNDER_REVIEW
        item.save(update_fields=["status", "updated_at"])

        report = compliance_reminder_report(self.tenant)

        missing_reviewer_codes = {row["code"] for row in report["buckets"]["missing_reviewer"]}
        self.assertIn("UGC-A-04", missing_reviewer_codes)
        escalation_codes = {row["code"] for row in report["escalations"]}
        self.assertIn("UGC-A-04", escalation_codes)

    def test_post_dry_run_does_not_audit_but_emit_records_single_audit_event(self):
        item = self._item("UGC-A-05")
        item.assigned_owner_membership = self._membership(self.owner)
        item.owner_due_at = timezone.now() - timedelta(days=5)
        item.status = TenantDisclosureItem.Status.DRAFT
        item.save(update_fields=["assigned_owner_membership", "owner_due_at", "status", "updated_at"])

        dry_run_response = self._client(self.admin).post(
            "/api/v1/disclosures/reminders/",
            {"dry_run": True},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(dry_run_response.status_code, 200)
        self.assertTrue(dry_run_response.data["dry_run"])
        self.assertFalse(
            AuditLog.objects.filter(tenant=self.tenant, action="disclosure.reminder_report_emitted").exists()
        )

        emit_response = self._client(self.admin).post(
            "/api/v1/disclosures/reminders/",
            {"dry_run": False},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(emit_response.status_code, 200)
        self.assertFalse(emit_response.data["dry_run"])
        self.assertTrue(emit_response.data["emitted"])
        self.assertTrue(
            AuditLog.objects.filter(tenant=self.tenant, action="disclosure.reminder_report_emitted").exists()
        )

    def test_post_emit_requires_assignment_permission(self):
        response = self._client(self.officer).post(
            "/api/v1/disclosures/reminders/",
            {"dry_run": False},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 403)

    def test_dashboard_includes_reminder_summary_without_mutating(self):
        item = self._item("UGC-A-06")
        item.assigned_owner_membership = self._membership(self.owner)
        item.owner_due_at = timezone.now() - timedelta(days=5)
        item.status = TenantDisclosureItem.Status.DRAFT
        item.save(update_fields=["assigned_owner_membership", "owner_due_at", "status", "updated_at"])
        before = AuditLog.objects.filter(tenant=self.tenant, action="disclosure.reminder_report_emitted").count()

        response = self._client(self.admin).get("/api/v1/disclosures/dashboard/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertIn("reminders", response.data)
        self.assertGreaterEqual(response.data["reminders"]["summary"]["owner_overdue"], 1)
        card_keys = {card["key"] for card in response.data["cards"]}
        self.assertIn("reminder_escalations", card_keys)
        self.assertEqual(
            AuditLog.objects.filter(tenant=self.tenant, action="disclosure.reminder_report_emitted").count(),
            before,
        )

    def test_management_command_is_dry_run_by_default_and_json_serializable(self):
        item = self._item("UGC-A-07")
        item.assigned_owner_membership = self._membership(self.owner)
        item.owner_due_at = timezone.now() - timedelta(days=5)
        item.status = TenantDisclosureItem.Status.DRAFT
        item.priority = TenantDisclosureItem.Priority.CRITICAL
        item.save(update_fields=["assigned_owner_membership", "owner_due_at", "status", "priority", "updated_at"])
        output = io.StringIO()

        call_command("evaluate_disclosure_reminders", "--tenant", "abc", "--format", "json", stdout=output)

        payload = json.loads(output.getvalue())
        self.assertTrue(payload["dry_run"])
        self.assertEqual(payload["tenant"]["slug"], "abc")
        self.assertGreaterEqual(payload["summary"]["owner_overdue"], 1)
        self.assertFalse(
            AuditLog.objects.filter(tenant=self.tenant, action="disclosure.reminder_report_emitted").exists()
        )

    def test_management_command_fail_on_critical_raises(self):
        item = self._item("UGC-A-08")
        item.assigned_owner_membership = self._membership(self.owner)
        item.owner_due_at = timezone.now() - timedelta(days=5)
        item.status = TenantDisclosureItem.Status.DRAFT
        item.priority = TenantDisclosureItem.Priority.CRITICAL
        item.save(update_fields=["assigned_owner_membership", "owner_due_at", "status", "priority", "updated_at"])

        with self.assertRaises(CommandError):
            call_command(
                "evaluate_disclosure_reminders",
                "--tenant",
                "abc",
                "--fail-on-critical",
                stdout=io.StringIO(),
            )
