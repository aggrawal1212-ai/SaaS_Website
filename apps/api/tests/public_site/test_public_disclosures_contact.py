from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.disclosures import services as disclosure_services
from apps.disclosures.models import TenantDisclosureItem, TenantDisclosureVersion
from apps.public_site.models import ContactDirectoryEntry
from apps.tenants.models import Tenant
from tests.helpers import create_member


class PublicDisclosuresContactTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
            primary_email="contact@abc.local",
            primary_phone="+91-7000000000",
            address="University Road",
            city="Chhatarpur",
            state="Madhya Pradesh",
            country="India",
        )
        cls.admin = create_member(cls.tenant, "admin@example.com", "TENANT_ADMIN")
        disclosure_services.ensure_checklist(cls.tenant)

    def test_public_contact_payload_contains_official_contact_and_ordered_directory(self):
        ContactDirectoryEntry.objects.create(
            tenant=self.tenant,
            name="Admission Helpdesk",
            designation="Admissions Office",
            department_name="Admissions",
            phone="+91-7111111111",
            email="admission@abc.local",
            sequence=20,
        )
        ContactDirectoryEntry.objects.create(
            tenant=self.tenant,
            name="Registrar Office",
            designation="Registrar",
            department_name="Administration",
            phone="+91-7222222222",
            email="registrar@abc.local",
            sequence=10,
        )

        response = APIClient().get("/api/v1/public/abc/contact/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["institution"]["email"], "contact@abc.local")
        self.assertEqual(response.data["institution"]["country"], "India")
        self.assertIn("University Road", response.data["institution"]["address_display"])
        self.assertEqual([row["name"] for row in response.data["directory"]], ["Registrar Office", "Admission Helpdesk"])

    def test_public_disclosure_summary_marks_due_soon_and_overdue_without_hiding_items(self):
        items = list(TenantDisclosureItem.objects.for_tenant(self.tenant).select_related("definition")[:2])
        self.assertGreaterEqual(len(items), 2)
        now = timezone.now()

        overdue_item = items[0]
        overdue_version = TenantDisclosureVersion.objects.create(
            tenant=self.tenant,
            item=overdue_item,
            version_number=1,
            title="Overdue public disclosure",
            content_body="Published but review is overdue.",
            status=TenantDisclosureVersion.Status.PUBLISHED,
            published_at=now - timezone.timedelta(days=60),
        )
        overdue_item.current_version = overdue_version
        overdue_item.status = TenantDisclosureItem.Status.PUBLISHED
        overdue_item.last_reviewed_at = now - timezone.timedelta(days=60)
        overdue_item.next_review_due_at = now - timezone.timedelta(days=1)
        overdue_item.save(update_fields=["current_version", "status", "last_reviewed_at", "next_review_due_at", "updated_at"])

        due_soon_item = items[1]
        due_soon_version = TenantDisclosureVersion.objects.create(
            tenant=self.tenant,
            item=due_soon_item,
            version_number=1,
            title="Due soon public disclosure",
            content_body="Published and review is due soon.",
            status=TenantDisclosureVersion.Status.PUBLISHED,
            published_at=now,
        )
        due_soon_item.current_version = due_soon_version
        due_soon_item.status = TenantDisclosureItem.Status.PUBLISHED
        due_soon_item.last_reviewed_at = now
        due_soon_item.next_review_due_at = now + timezone.timedelta(days=5)
        due_soon_item.save(update_fields=["current_version", "status", "last_reviewed_at", "next_review_due_at", "updated_at"])

        response = APIClient().get("/api/v1/public/abc/disclosures/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["summary"]["published_items"], 2)
        self.assertEqual(response.data["summary"]["review_overdue_items"], 1)
        self.assertEqual(response.data["summary"]["review_due_soon_items"], 1)
        freshness_by_code = {row["code"]: row["freshness"]["status"] for row in response.data["results"]}
        self.assertEqual(freshness_by_code[overdue_item.definition.code], "overdue")
        self.assertEqual(freshness_by_code[due_soon_item.definition.code], "due_soon")
