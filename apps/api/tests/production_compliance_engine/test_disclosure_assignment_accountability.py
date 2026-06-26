from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import TenantUserMembership
from apps.audit.models import AuditLog
from apps.disclosures.models import TenantDisclosureItem
from apps.disclosures.services import ensure_checklist
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_A = "abc.heiplatform.local"
HOST_B = "xyz.heiplatform.local"


class DisclosureAssignmentAccountabilityTests(TestCase):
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
        cls.admin = create_member(cls.tenant, "admin-p6-assign@example.com", "TENANT_ADMIN")
        cls.owner = create_member(cls.tenant, "owner-p6-assign@example.com", "DISCLOSURE_OFFICER")
        cls.reviewer = create_member(cls.tenant, "reviewer-p6-assign@example.com", "DISCLOSURE_APPROVER")
        cls.officer = create_member(cls.tenant, "officer-p6-assign@example.com", "DISCLOSURE_OFFICER")
        cls.other_tenant_owner = create_member(cls.tenant_b, "owner-p6-other@example.com", "DISCLOSURE_OFFICER")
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

    def test_tenant_admin_can_assign_owner_with_due_date_and_priority(self):
        item = self._item()
        owner_membership = self._membership(self.owner)
        due_at = (timezone.now() + timedelta(days=10)).replace(microsecond=0)

        response = self._client(self.admin).patch(
            f"/api/v1/disclosures/items/{item.id}/assignment/",
            {
                "assigned_owner_membership_id": str(owner_membership.id),
                "owner_due_at": due_at.isoformat().replace("+00:00", "Z"),
                "priority": "high",
                "assignment_notes": "Owner to collect latest statutory document.",
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["assigned_owner"]["id"], str(owner_membership.id))
        self.assertEqual(response.data["assigned_owner"]["email"], self.owner.email)
        self.assertEqual(response.data["priority"], "high")
        self.assertIn("statutory document", response.data["assignment_notes"])

        item.refresh_from_db()
        self.assertEqual(item.assigned_owner_membership_id, owner_membership.id)
        self.assertEqual(item.assignment_updated_by_id, self.admin.id)
        self.assertTrue(
            AuditLog.objects.filter(
                tenant=self.tenant,
                action="disclosure.assignment_updated",
                object_id=item.id,
            ).exists()
        )

    def test_tenant_admin_can_assign_reviewer_and_dashboard_shows_labels(self):
        item = self._item("UGC-A-02")
        owner_membership = self._membership(self.owner)
        reviewer_membership = self._membership(self.reviewer)

        response = self._client(self.admin).patch(
            f"/api/v1/disclosures/items/{item.id}/assignment/",
            {
                "assigned_owner_membership_id": str(owner_membership.id),
                "assigned_reviewer_membership_id": str(reviewer_membership.id),
                "review_due_at": (timezone.now() + timedelta(days=15)).isoformat(),
                "priority": "critical",
            },
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["assigned_reviewer"]["id"], str(reviewer_membership.id))

        dashboard = self._client(self.admin).get("/api/v1/disclosures/dashboard/", HTTP_HOST=HOST_A)

        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual(dashboard.data["summary"]["assigned_owner_items"], 1)
        self.assertEqual(dashboard.data["summary"]["assigned_reviewer_items"], 1)
        rows = dashboard.data["attention"]["critical_missing"]
        assigned_row = next(row for row in rows if row["code"] == "UGC-A-02")
        self.assertEqual(assigned_row["assigned_owner"]["email"], self.owner.email)
        self.assertEqual(assigned_row["assigned_reviewer"]["email"], self.reviewer.email)
        self.assertEqual(assigned_row["priority"], "critical")

    def test_cross_tenant_membership_assignment_is_rejected(self):
        item = self._item("UGC-A-03")
        other_membership = self._membership(self.other_tenant_owner, tenant=self.tenant_b)

        response = self._client(self.admin).patch(
            f"/api/v1/disclosures/items/{item.id}/assignment/",
            {"assigned_owner_membership_id": str(other_membership.id)},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 400)
        item.refresh_from_db()
        self.assertIsNone(item.assigned_owner_membership_id)

    def test_non_admin_without_assignment_permission_cannot_assign(self):
        item = self._item("UGC-A-04")
        owner_membership = self._membership(self.owner)

        response = self._client(self.officer).patch(
            f"/api/v1/disclosures/items/{item.id}/assignment/",
            {"assigned_owner_membership_id": str(owner_membership.id)},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 403)
        item.refresh_from_db()
        self.assertIsNone(item.assigned_owner_membership_id)

    def test_assigned_to_me_queue_is_tenant_scoped(self):
        item_a = self._item("UGC-A-05")
        item_b = self._item("UGC-A-05", tenant=self.tenant_b)
        owner_membership = self._membership(self.owner)
        other_membership = self._membership(self.other_tenant_owner, tenant=self.tenant_b)
        item_a.assigned_owner_membership = owner_membership
        item_a.save(update_fields=["assigned_owner_membership", "updated_at"])
        item_b.assigned_owner_membership = other_membership
        item_b.save(update_fields=["assigned_owner_membership", "updated_at"])

        response = self._client(self.owner).get("/api/v1/disclosures/assigned-to-me/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["summary"]["owned_items"], 1)
        self.assertEqual(response.data["owned_items"][0]["code"], "UGC-A-05")
        self.assertEqual(response.data["membership"]["email"], self.owner.email)


    def test_dashboard_surfaces_unassigned_mandatory_queue_for_frontend(self):
        assigned_item = self._item("UGC-A-07")
        unassigned_item = self._item("UGC-A-08")
        assigned_item.assigned_owner_membership = self._membership(self.owner)
        assigned_item.save(update_fields=["assigned_owner_membership", "updated_at"])

        response = self._client(self.admin).get("/api/v1/disclosures/dashboard/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.data["summary"]["unassigned_mandatory_items"], 1)
        queue_codes = {row["code"] for row in response.data["attention"]["unassigned_mandatory"]}
        self.assertIn(unassigned_item.definition.code, queue_codes)
        self.assertNotIn(assigned_item.definition.code, queue_codes)

    def test_delete_assignment_clears_owner_reviewer_due_dates_and_notes(self):
        item = self._item("UGC-A-06")
        item.assigned_owner_membership = self._membership(self.owner)
        item.assigned_reviewer_membership = self._membership(self.reviewer)
        item.priority = TenantDisclosureItem.Priority.CRITICAL
        item.assignment_notes = "temporary assignment"
        item.owner_due_at = timezone.now() + timedelta(days=3)
        item.review_due_at = timezone.now() + timedelta(days=4)
        item.save(
            update_fields=[
                "assigned_owner_membership",
                "assigned_reviewer_membership",
                "priority",
                "assignment_notes",
                "owner_due_at",
                "review_due_at",
                "updated_at",
            ]
        )

        response = self._client(self.admin).delete(
            f"/api/v1/disclosures/items/{item.id}/assignment/",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["assigned_owner"])
        self.assertIsNone(response.data["assigned_reviewer"])
        self.assertEqual(response.data["priority"], "normal")
        self.assertEqual(response.data["assignment_notes"], "")
