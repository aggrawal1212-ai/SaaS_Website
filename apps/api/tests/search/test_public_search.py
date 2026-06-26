from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.disclosures.models import TenantDisclosureItem
from apps.documents.models import DocumentCategory, FileAsset
from apps.public_site.models import ContentStatus, Notice, PublicPage
from apps.search.services import index_notice, index_public_document, index_public_page
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "abc.heiplatform.local"


class PublicSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University", slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY, status=Tenant.Status.ACTIVE,
        )
        cls.tenant_b = Tenant.objects.create(
            name="XYZ College", slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE, status=Tenant.Status.ACTIVE,
        )
        cls.officer = create_member(cls.tenant, "officer@example.com", "DISCLOSURE_OFFICER")
        cls.approver = create_member(cls.tenant, "approver@example.com", "DISCLOSURE_APPROVER")

    def _publish_about_item(self):
        item = TenantDisclosureItem.objects.get(tenant=self.tenant, definition__code="UGC-A-01")
        officer = APIClient()
        officer.force_authenticate(self.officer)
        approver = APIClient()
        approver.force_authenticate(self.approver)
        base = f"/api/v1/disclosures/items/{item.id}"
        officer.patch(
            f"{base}/draft/",
            {"title": "About ABC University", "content_body": "Founded in 1950 in Pune."},
            HTTP_HOST=HOST,
        )
        officer.post(f"{base}/submit/", HTTP_HOST=HOST)
        approver.post(f"{base}/approve/", HTTP_HOST=HOST)
        approver.post(f"{base}/publish/", HTTP_HOST=HOST)
        return item

    def test_published_disclosure_is_searchable_publicly(self):
        self._publish_about_item()
        response = APIClient().get(
            "/api/v1/public/abc/search/", {"q": "Founded"}, HTTP_HOST=HOST
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["title"], "About ABC University")
        self.assertEqual(response.data["results"][0]["source_label"], "UGC disclosure")

    def test_published_public_page_is_searchable_publicly(self):
        page = PublicPage.objects.create(
            tenant=self.tenant,
            slug="iqac",
            title="IQAC",
            content_body="Internal Quality Assurance Cell annual quality initiatives.",
            status=ContentStatus.PUBLISHED,
            published_at=timezone.now(),
        )
        index_public_page(page)

        response = APIClient().get(
            "/api/v1/public/abc/search/", {"q": "Quality Assurance"}, HTTP_HOST=HOST
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["title"], "IQAC")
        self.assertEqual(response.data["results"][0]["source_label"], "Public page")

    def test_published_notice_is_searchable_publicly(self):
        notice = Notice.objects.create(
            tenant=self.tenant,
            title="Admission Counselling Schedule",
            body="Counselling will be held in the main auditorium.",
            notice_type=Notice.NoticeType.ADMISSION,
            status=ContentStatus.PUBLISHED,
            published_at=timezone.now(),
        )
        index_notice(notice)

        response = APIClient().get(
            "/api/v1/public/abc/search/", {"q": "Counselling"}, HTTP_HOST=HOST
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["title"], "Admission Counselling Schedule")
        self.assertEqual(response.data["results"][0]["source_label"], "Notice")


    def test_source_type_filter_limits_results_and_returns_counts(self):
        page = PublicPage.objects.create(
            tenant=self.tenant,
            slug="quality-policy",
            title="Quality Policy",
            content_body="Quality assurance policy for students and staff.",
            status=ContentStatus.PUBLISHED,
            published_at=timezone.now(),
        )
        notice = Notice.objects.create(
            tenant=self.tenant,
            title="Quality Workshop Notice",
            body="Quality workshop for faculty members.",
            status=ContentStatus.PUBLISHED,
            published_at=timezone.now(),
        )
        index_public_page(page)
        index_notice(notice)

        response = APIClient().get(
            "/api/v1/public/abc/search/",
            {"q": "Quality", "source_type": "notice"},
            HTTP_HOST=HOST,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["source_type"], "notice")
        self.assertEqual(response.data["pagination"]["count"], 1)
        self.assertEqual(response.data["pagination"]["unfiltered_count"], 2)
        self.assertEqual([row["source_type"] for row in response.data["results"]], ["notice"])
        counts = {row["key"]: row["count"] for row in response.data["source_types"]}
        self.assertEqual(counts["all"], 2)
        self.assertEqual(counts["public_page"], 1)
        self.assertEqual(counts["notice"], 1)

    def test_invalid_source_type_is_rejected_without_exposing_internal_namespaces(self):
        response = APIClient().get(
            "/api/v1/public/abc/search/",
            {"q": "Quality", "source_type": "tenant_user"},
            HTTP_HOST=HOST,
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["allowed_source_types"], ["all", "disclosure_item", "public_page", "notice", "document"])

    def test_public_search_is_paginated_with_safe_limit_cap(self):
        for index in range(12):
            page = PublicPage.objects.create(
                tenant=self.tenant,
                slug=f"quality-page-{index}",
                title=f"Quality Page {index:02d}",
                content_body="Quality policy content.",
                status=ContentStatus.PUBLISHED,
                published_at=timezone.now(),
            )
            index_public_page(page)

        response = APIClient().get(
            "/api/v1/public/abc/search/",
            {"q": "Quality", "limit": "5", "offset": "5"},
            HTTP_HOST=HOST,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["pagination"]["count"], 12)
        self.assertEqual(response.data["pagination"]["limit"], 5)
        self.assertEqual(response.data["pagination"]["offset"], 5)
        self.assertEqual(response.data["pagination"]["next_offset"], 10)
        self.assertEqual(response.data["pagination"]["previous_offset"], 0)
        self.assertEqual(len(response.data["results"]), 5)

    def test_public_document_search_includes_only_public_assets(self):
        category = DocumentCategory.objects.create(
            tenant=self.tenant,
            key="downloads",
            name="Downloads",
            audience=DocumentCategory.Audience.PUBLIC,
            public_by_default=True,
        )
        public_asset = FileAsset.objects.create(
            tenant=self.tenant,
            category=category,
            original_filename="Quality Manual.pdf",
            mime_type="application/pdf",
            size_bytes=128,
            storage_path="tenant/abc/quality-manual.pdf",
            visibility=FileAsset.Visibility.PUBLIC,
        )
        private_asset = FileAsset.objects.create(
            tenant=self.tenant,
            category=category,
            original_filename="Quality Private Notes.pdf",
            mime_type="application/pdf",
            size_bytes=128,
            storage_path="tenant/abc/private-quality.pdf",
            visibility=FileAsset.Visibility.TENANT_PRIVATE,
        )
        index_public_document(public_asset)
        index_public_document(private_asset)

        response = APIClient().get(
            "/api/v1/public/abc/search/",
            {"q": "Quality", "source_type": "document"},
            HTTP_HOST=HOST,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["title"] for row in response.data["results"]], ["Quality Manual.pdf"])

    def test_search_is_tenant_scoped(self):
        self._publish_about_item()
        response = APIClient().get(
            "/api/v1/public/xyz/search/", {"q": "Founded"}, HTTP_HOST="xyz.heiplatform.local"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"], [])

    def test_empty_query_returns_no_results(self):
        self._publish_about_item()
        response = APIClient().get("/api/v1/public/abc/search/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"], [])

    def test_reindex_requires_permission(self):
        client = APIClient()
        client.force_authenticate(self.officer)
        response = client.post("/api/v1/search/reindex/", HTTP_HOST=HOST)
        self.assertEqual(response.status_code, 403)
