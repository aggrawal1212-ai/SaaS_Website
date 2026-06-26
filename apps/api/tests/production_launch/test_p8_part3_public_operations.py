from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.disclosures.models import DisclosureItemDefinition, TenantDisclosureDocument, TenantDisclosureItem, TenantDisclosureVersion
from apps.documents.models import FileAsset
from apps.public_site.models import ContentStatus, GalleryAlbum, GalleryImage, Notice, PublicNavigationItem, PublicPage
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "ops.heiplatform.local"


class P8Part3PublicOperationsReadinessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="Operations University",
            slug="ops",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "ops-admin@example.com", "TENANT_ADMIN")

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def test_public_operations_report_consolidates_launch_blockers(self):
        PublicNavigationItem.objects.create(
            tenant=self.tenant,
            label="Empty anchor",
            url="",
            link_type=PublicNavigationItem.LinkType.ANCHOR,
            menu_area=PublicNavigationItem.MenuArea.MAIN,
        )
        PublicPage.objects.create(
            tenant=self.tenant,
            slug="draft-about",
            title="Draft About",
            status=ContentStatus.DRAFT,
        )
        Notice.objects.create(
            tenant=self.tenant,
            title="Draft Notice",
            status=ContentStatus.DRAFT,
        )
        album = GalleryAlbum.objects.create(
            tenant=self.tenant,
            title="Campus",
            slug="campus",
            status=ContentStatus.PUBLISHED,
        )
        image = FileAsset.objects.create(
            tenant=self.tenant,
            original_filename="campus.jpg",
            mime_type="image/jpeg",
            visibility=FileAsset.Visibility.PUBLIC,
            metadata={},
        )
        GalleryImage.objects.create(tenant=self.tenant, album=album, file_asset=image, caption="")

        definition = DisclosureItemDefinition.objects.first()
        item = TenantDisclosureItem.objects.create(
            tenant=self.tenant,
            definition=definition,
            status=TenantDisclosureItem.Status.PUBLISHED,
            next_review_due_at=timezone.now() - timedelta(days=1),
        )
        version = TenantDisclosureVersion.objects.create(
            tenant=self.tenant,
            item=item,
            version_number=1,
            title="Outdated evidence",
            status=TenantDisclosureVersion.Status.PUBLISHED,
        )
        evidence = FileAsset.objects.create(
            tenant=self.tenant,
            original_filename="old-disclosure.pdf",
            mime_type="application/pdf",
            visibility=FileAsset.Visibility.PUBLIC,
        )
        TenantDisclosureDocument.objects.create(
            tenant=self.tenant,
            version=version,
            file_asset=evidence,
            evidence_expires_at=timezone.now() - timedelta(days=1),
        )

        response = self._client().get("/api/v1/website/public-operations/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["tenant"], "ops")
        self.assertEqual(response.data["status"], "blocked")
        checks = {item["key"]: item for item in response.data["checks"]}
        self.assertFalse(checks["operations-broken-links"]["passed"])
        self.assertFalse(checks["operations-contact-visible"]["passed"])
        self.assertFalse(checks["operations-public-alt-text"]["passed"])
        self.assertFalse(checks["operations-unpublished-drafts"]["passed"])
        self.assertFalse(checks["operations-disclosure-freshness"]["passed"])
        self.assertTrue(checks["operations-public-availability"]["passed"])
        self.assertGreaterEqual(response.data["summary"]["critical_open"], 3)
        self.assertGreaterEqual(response.data["summary"]["alt_issue_count"], 1)
        self.assertGreaterEqual(response.data["summary"]["disclosure_issue_count"], 1)

    def test_launch_center_includes_public_operations_stage(self):
        response = self._client().get("/api/v1/website/launch-center/", HTTP_HOST=HOST)

        self.assertEqual(response.status_code, 200)
        stages = {stage["key"]: stage for stage in response.data["stages"]}
        self.assertIn("operations", stages)
        self.assertIn("public_operations", response.data["source_reports"])
        operation_keys = {item["key"] for item in stages["operations"]["items"]}
        self.assertIn("operations-contact-visible", operation_keys)
        self.assertIn("operations-public-availability", operation_keys)
