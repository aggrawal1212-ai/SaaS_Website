from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.documents.models import DocumentCategory, FileAsset
from apps.public_site.models import ContentStatus, Notice, NoticeCategory
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "abc.heiplatform.local"


class PublicContentMediaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
            primary_email="contact@abc.local",
        )
        cls.admin = create_member(cls.tenant, "content-admin@example.com", "TENANT_ADMIN")

    def _client(self):
        client = APIClient()
        client.force_authenticate(self.admin)
        return client

    def _upload_private_file(self, filename="notice.pdf", body=b"%PDF notice", content_type="application/pdf"):
        response = self._client().post(
            "/api/v1/documents/",
            {"file": SimpleUploadedFile(filename, body, content_type=content_type)},
            format="multipart",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 201, response.data)
        return FileAsset.objects.get(pk=response.data["id"])

    def test_publishing_notice_makes_attachment_public_and_public_endpoint_exposes_it(self):
        category = NoticeCategory.objects.create(
            tenant=self.tenant,
            key="admissions",
            name="Admission Notices",
            audience=NoticeCategory.Audience.APPLICANT,
        )
        asset = self._upload_private_file("admission-notice.pdf")
        self.assertEqual(asset.visibility, FileAsset.Visibility.TENANT_PRIVATE)

        response = self._client().post(
            "/api/v1/notices/",
            {
                "title": "Admission schedule released",
                "body": "Applicants should read the attached notice.",
                "notice_type": Notice.NoticeType.ADMISSION,
                "category": str(category.id),
                "status": ContentStatus.PUBLISHED,
                "file_asset": str(asset.id),
            },
            format="json",
            HTTP_HOST=HOST,
        )

        self.assertEqual(response.status_code, 201, response.data)
        asset.refresh_from_db()
        self.assertEqual(asset.visibility, FileAsset.Visibility.PUBLIC)

        public_response = APIClient().get("/api/v1/public/abc/notices/?category=admissions")
        self.assertEqual(public_response.status_code, 200)
        self.assertEqual(len(public_response.data["results"]), 1)
        self.assertEqual(public_response.data["results"][0]["file_name"], "admission-notice.pdf")
        self.assertTrue(public_response.data["results"][0]["file_url"])

    def test_public_notice_category_counts_only_published_current_notices(self):
        category = NoticeCategory.objects.create(
            tenant=self.tenant,
            key="general",
            name="General Notices",
        )
        Notice.objects.create(
            tenant=self.tenant,
            category=category,
            title="Published current",
            status=ContentStatus.PUBLISHED,
            published_at=timezone.now(),
        )
        Notice.objects.create(
            tenant=self.tenant,
            category=category,
            title="Draft hidden",
            status=ContentStatus.DRAFT,
        )
        Notice.objects.create(
            tenant=self.tenant,
            category=category,
            title="Expired hidden",
            status=ContentStatus.PUBLISHED,
            published_at=timezone.now() - timezone.timedelta(days=10),
            expires_at=timezone.now() - timezone.timedelta(days=1),
        )

        response = APIClient().get("/api/v1/public/abc/notices/")

        self.assertEqual(response.status_code, 200)
        categories = {row["key"]: row for row in response.data["categories"]}
        self.assertEqual(categories["general"]["notice_count"], 1)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["title"], "Published current")

    def test_public_documents_support_search_and_public_only_results(self):
        category = DocumentCategory.objects.create(
            tenant=self.tenant,
            key="academics",
            name="Academic Documents",
            public_by_default=True,
        )
        public_asset = self._upload_private_file("syllabus-2026.pdf", body=b"%PDF syllabus")
        public_asset.category = category
        public_asset.visibility = FileAsset.Visibility.PUBLIC
        public_asset.metadata = {"title": "Physics syllabus 2026"}
        public_asset.save(update_fields=["category", "visibility", "metadata", "updated_at"])

        private_asset = self._upload_private_file("private-syllabus.pdf", body=b"%PDF private")
        private_asset.metadata = {"title": "Private syllabus"}
        private_asset.save(update_fields=["metadata", "updated_at"])

        response = APIClient().get("/api/v1/public/abc/documents/?q=physics")

        self.assertEqual(response.status_code, 200)
        titles = {row["title"] for row in response.data["results"]}
        self.assertIn("Physics syllabus 2026", titles)
        self.assertNotIn("Private syllabus", titles)
