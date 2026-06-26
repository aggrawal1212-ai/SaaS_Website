from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.disclosures.models import TenantDisclosureItem
from apps.notifications.models import Notification
from apps.notifications.services import create_notification, generate_disclosure_review_reminders
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST_ABC = "abc.heiplatform.local"
HOST_XYZ = "xyz.heiplatform.local"


class NotificationApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant_a = Tenant.objects.create(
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
        cls.admin_a = create_member(cls.tenant_a, "admin-a@example.com", "TENANT_ADMIN")
        cls.officer_a = create_member(cls.tenant_a, "officer-a@example.com", "DISCLOSURE_OFFICER")
        cls.approver_a = create_member(cls.tenant_a, "approver-a@example.com", "DISCLOSURE_APPROVER")
        cls.admin_b = create_member(cls.tenant_b, "admin-b@example.com", "TENANT_ADMIN")

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_notifications_are_recipient_and_tenant_scoped(self):
        create_notification(
            tenant=self.tenant_a,
            recipient_user=self.admin_a,
            title="ABC notification",
            message="Visible to ABC admin only.",
        )
        create_notification(
            tenant=self.tenant_b,
            recipient_user=self.admin_b,
            title="XYZ notification",
        )
        create_notification(
            tenant=self.tenant_a,
            recipient_user=self.officer_a,
            title="Officer notification",
        )

        response = self._client(self.admin_a).get("/api/v1/notifications/", HTTP_HOST=HOST_ABC)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["title"], "ABC notification")

    def test_mark_read_and_archive_only_affect_current_user_notification(self):
        notification, _ = create_notification(
            tenant=self.tenant_a,
            recipient_user=self.admin_a,
            title="Read me",
        )
        other, _ = create_notification(
            tenant=self.tenant_a,
            recipient_user=self.officer_a,
            title="Not yours",
        )

        client = self._client(self.admin_a)
        response = client.post(f"/api/v1/notifications/{notification.id}/read/", HTTP_HOST=HOST_ABC)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "read")

        response = client.post(f"/api/v1/notifications/{other.id}/archive/", HTTP_HOST=HOST_ABC)
        self.assertEqual(response.status_code, 404)

    def test_generate_disclosure_review_reminders_is_idempotent(self):
        item = TenantDisclosureItem.objects.get(tenant=self.tenant_a, definition__code="UGC-A-01")
        item.next_review_due_at = timezone.now() + timedelta(days=3)
        item.status = TenantDisclosureItem.Status.PUBLISHED
        item.save(update_fields=["next_review_due_at", "status", "updated_at"])

        first = generate_disclosure_review_reminders(tenant=self.tenant_a, window_days=14)
        second = generate_disclosure_review_reminders(tenant=self.tenant_a, window_days=14)

        self.assertEqual(first.scanned_items, 1)
        self.assertEqual(first.created_count, 3)  # tenant admin + disclosure officer + approver
        self.assertEqual(second.created_count, 0)
        self.assertEqual(second.existing_count, 3)
        self.assertEqual(Notification.objects.filter(tenant=self.tenant_a).count(), 3)

    def test_generate_reminders_api_requires_tenant_permission_and_returns_counts(self):
        item = TenantDisclosureItem.objects.get(tenant=self.tenant_a, definition__code="UGC-A-01")
        item.next_review_due_at = timezone.now() - timedelta(days=1)
        item.status = TenantDisclosureItem.Status.PUBLISHED
        item.save(update_fields=["next_review_due_at", "status", "updated_at"])

        response = self._client(self.admin_a).post(
            "/api/v1/notifications/generate-disclosure-review-reminders/",
            {"window_days": 14},
            format="json",
            HTTP_HOST=HOST_ABC,
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["scanned_items"], 1)
        self.assertEqual(response.data["created_count"], 3)

    def test_summary_counts_current_user_notifications(self):
        create_notification(
            tenant=self.tenant_a,
            recipient_user=self.admin_a,
            title="Critical",
            severity=Notification.Severity.CRITICAL,
            category=Notification.Category.DISCLOSURE_REVIEW,
        )
        read_notification, _ = create_notification(
            tenant=self.tenant_a,
            recipient_user=self.admin_a,
            title="Read",
            severity=Notification.Severity.WARNING,
        )
        read_notification.status = Notification.Status.READ
        read_notification.save(update_fields=["status", "updated_at"])

        response = self._client(self.admin_a).get("/api/v1/notifications/summary/", HTTP_HOST=HOST_ABC)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total"], 2)
        self.assertEqual(response.data["unread"], 1)
        self.assertEqual(response.data["critical"], 1)
        self.assertEqual(response.data["warning"], 0)
        self.assertEqual(response.data["by_category"]["disclosure_review"], 1)
