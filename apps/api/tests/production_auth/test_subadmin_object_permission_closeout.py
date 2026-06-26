from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import SubAdminAccessProfile, TenantUserMembership, User
from apps.accounts.subadmin_access import sync_subadmin_access_profile
from apps.disclosures.models import TenantDisclosureItem, TenantDisclosureVersion
from apps.documents.models import FileAsset
from apps.public_site.models import ContentStatus, GalleryAlbum, Notice, PublicNavigationItem
from apps.tenants.models import Tenant
from apps.website_config.models import FooterColumn, HomepageSection, PublicLinkGroup
from tests.helpers import create_member


HOST = "p3.heiplatform.local"


class SubAdminObjectPermissionCloseoutTests(TestCase):
    """P3 acceptance tests for no-code sub-admin area boundaries.

    P2 already proves tenant isolation. These P3 tests prove that a valid
    sub-admin inside the same institution cannot browse or mutate dashboard
    areas that were not assigned by the Master Admin merely because the base
    website.view permission is present.
    """

    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="P3 University",
            slug="p3",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "p3-admin@example.com", "TENANT_ADMIN")

        cls.homepage_section = HomepageSection.objects.create(
            tenant=cls.tenant,
            section_key="hero",
            title="Hero",
            section_type=HomepageSection.SectionType.HERO_SLIDER,
            sequence=1,
        )
        cls.nav_item = PublicNavigationItem.objects.create(
            tenant=cls.tenant,
            label="Home",
            url="/",
            link_type=PublicNavigationItem.LinkType.EXTERNAL_URL,
            sequence=1,
        )
        cls.footer_column = FooterColumn.objects.create(
            tenant=cls.tenant,
            title="Footer",
            sequence=1,
        )
        cls.quick_link_group = PublicLinkGroup.objects.create(
            tenant=cls.tenant,
            name="Quick Links",
            area=PublicLinkGroup.Area.HOMEPAGE,
            sequence=1,
        )
        cls.notice = Notice.objects.create(tenant=cls.tenant, title="Draft notice")
        cls.gallery_album = GalleryAlbum.objects.create(
            tenant=cls.tenant,
            title="Campus",
            slug="campus",
            status=ContentStatus.DRAFT,
        )
        cls.disclosure_item = TenantDisclosureItem.objects.get(
            tenant=cls.tenant,
            definition__code="UGC-A-01",
        )

        cls.page_editor = cls._make_subadmin(
            email="page-editor-p3@example.com",
            template="page_editor",
            area_keys=["pages", "media"],
            page_scope=SubAdminAccessProfile.PageScope.SELECTED,
        )
        cls.homepage_manager = cls._make_subadmin(
            email="homepage-manager-p3@example.com",
            template="homepage_manager",
            area_keys=["homepage", "media", "health"],
            page_scope=SubAdminAccessProfile.PageScope.NONE,
        )
        cls.navigation_manager = cls._make_subadmin(
            email="navigation-manager-p3@example.com",
            template="custom",
            area_keys=["navigation"],
            page_scope=SubAdminAccessProfile.PageScope.NONE,
        )
        cls.notice_manager = cls._make_subadmin(
            email="notice-manager-p3@example.com",
            template="notice_manager",
            area_keys=["notices", "media"],
            page_scope=SubAdminAccessProfile.PageScope.NONE,
        )
        cls.media_manager = cls._make_subadmin(
            email="media-manager-p3@example.com",
            template="media_manager",
            area_keys=["media", "gallery"],
            page_scope=SubAdminAccessProfile.PageScope.NONE,
        )
        cls.compliance_assistant = cls._make_subadmin(
            email="compliance-assistant-p3@example.com",
            template="compliance_assistant",
            area_keys=["compliance", "media", "health"],
            page_scope=SubAdminAccessProfile.PageScope.SELECTED,
        )

    @classmethod
    def _make_subadmin(cls, *, email, template, area_keys, page_scope):
        user = User.objects.create_user(email=email, password="test-pass-12345", full_name=email)
        membership = TenantUserMembership.objects.create(
            tenant=cls.tenant,
            user=user,
            status=TenantUserMembership.Status.ACTIVE,
            membership_type=TenantUserMembership.MembershipType.STAFF,
        )
        profile = SubAdminAccessProfile.objects.create(
            tenant=cls.tenant,
            membership=membership,
            access_template_key=template,
            area_keys=area_keys,
            page_scope=page_scope,
        )
        sync_subadmin_access_profile(profile)
        return user

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_page_editor_cannot_read_unassigned_builder_areas(self):
        client = self._client(self.page_editor)
        denied_paths = [
            "/api/v1/website/homepage-sections/",
            "/api/v1/website/homepage-section-types/",
            "/api/v1/website/navigation/",
            "/api/v1/website/navigation/tree/",
            "/api/v1/website/footer-columns/",
            "/api/v1/website/quick-link-groups/",
            "/api/v1/notices/",
            "/api/v1/gallery/albums/",
        ]
        for path in denied_paths:
            with self.subTest(path=path):
                response = client.get(path, HTTP_HOST=HOST)
                self.assertEqual(response.status_code, 403, response.data)

    def test_page_editor_keeps_assigned_media_access(self):
        client = self._client(self.page_editor)
        documents = client.get("/api/v1/documents/", HTTP_HOST=HOST)
        self.assertEqual(documents.status_code, 200, documents.data)

        website_media = client.get("/api/v1/website/media-assets/", HTTP_HOST=HOST)
        self.assertEqual(website_media.status_code, 200, website_media.data)

    def test_homepage_manager_can_read_homepage_but_not_navigation_or_notices(self):
        client = self._client(self.homepage_manager)
        self.assertEqual(client.get("/api/v1/website/homepage-sections/", HTTP_HOST=HOST).status_code, 200)
        self.assertEqual(client.get("/api/v1/website/navigation/", HTTP_HOST=HOST).status_code, 403)
        self.assertEqual(client.get("/api/v1/notices/", HTTP_HOST=HOST).status_code, 403)

    def test_navigation_manager_can_manage_menus_footer_and_quick_links_only(self):
        client = self._client(self.navigation_manager)
        self.assertEqual(client.get("/api/v1/website/navigation/", HTTP_HOST=HOST).status_code, 200)
        self.assertEqual(client.get("/api/v1/website/footer-columns/", HTTP_HOST=HOST).status_code, 200)
        self.assertEqual(client.get("/api/v1/website/quick-link-groups/", HTTP_HOST=HOST).status_code, 200)

        create_group = client.post(
            "/api/v1/website/quick-link-groups/",
            {"name": "Student Links", "area": "homepage", "sequence": 2},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(create_group.status_code, 201, create_group.data)
        self.assertEqual(client.get("/api/v1/website/homepage-sections/", HTTP_HOST=HOST).status_code, 403)
        self.assertEqual(client.get("/api/v1/documents/", HTTP_HOST=HOST).status_code, 403)

    def test_notice_manager_can_draft_but_cannot_publish_notice(self):
        client = self._client(self.notice_manager)
        draft = client.post(
            "/api/v1/notices/",
            {"title": "Admission draft", "body": "Draft only", "status": ContentStatus.DRAFT},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(draft.status_code, 201, draft.data)

        published = client.post(
            "/api/v1/notices/",
            {"title": "Admission published", "body": "Should fail", "status": ContentStatus.PUBLISHED},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(published.status_code, 403, published.data)
        self.assertFalse(Notice.objects.filter(tenant=self.tenant, title="Admission published").exists())

    def test_media_manager_can_upload_private_file_but_not_make_file_public(self):
        client = self._client(self.media_manager)
        private_upload = client.post(
            "/api/v1/documents/",
            {"file": SimpleUploadedFile("private.pdf", b"%PDF-1.4 private", content_type="application/pdf")},
            format="multipart",
            HTTP_HOST=HOST,
        )
        self.assertEqual(private_upload.status_code, 201, private_upload.data)
        self.assertEqual(private_upload.data["visibility"], FileAsset.Visibility.TENANT_PRIVATE)

        public_upload = client.post(
            "/api/v1/documents/",
            {
                "file": SimpleUploadedFile("public.pdf", b"%PDF-1.4 public", content_type="application/pdf"),
                "visibility": FileAsset.Visibility.PUBLIC,
            },
            format="multipart",
            HTTP_HOST=HOST,
        )
        self.assertEqual(public_upload.status_code, 403, public_upload.data)
        self.assertFalse(FileAsset.objects.filter(tenant=self.tenant, original_filename="public.pdf").exists())

    def test_compliance_assistant_can_prepare_but_cannot_publish_disclosure(self):
        client = self._client(self.compliance_assistant)
        draft = client.patch(
            f"/api/v1/disclosures/items/{self.disclosure_item.id}/draft/",
            {"title": "Annual disclosure", "content_body": "Prepared by assistant."},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(draft.status_code, 200, draft.data)

        submit = client.post(f"/api/v1/disclosures/items/{self.disclosure_item.id}/submit/", {}, HTTP_HOST=HOST)
        self.assertEqual(submit.status_code, 200, submit.data)

        publish = client.post(f"/api/v1/disclosures/items/{self.disclosure_item.id}/publish/", {}, HTTP_HOST=HOST)
        self.assertEqual(publish.status_code, 403, publish.data)
        self.disclosure_item.refresh_from_db()
        self.assertNotEqual(self.disclosure_item.status, TenantDisclosureItem.Status.PUBLISHED)

    def test_tenant_admin_remains_unrestricted_by_subadmin_area_gates(self):
        client = self._client(self.admin)
        admin_paths = [
            "/api/v1/website/homepage-sections/",
            "/api/v1/website/navigation/",
            "/api/v1/website/footer-columns/",
            "/api/v1/website/quick-link-groups/",
            "/api/v1/notices/",
            "/api/v1/gallery/albums/",
            "/api/v1/documents/",
        ]
        for path in admin_paths:
            with self.subTest(path=path):
                response = client.get(path, HTTP_HOST=HOST)
                self.assertEqual(response.status_code, 200, response.data)
