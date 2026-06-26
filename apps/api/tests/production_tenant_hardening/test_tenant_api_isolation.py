from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.academics.models import Department, FeeStructure, Program
from apps.audit.models import AuditLog
from apps.accounts.models import SubAdminAccessProfile, TenantUserMembership, User
from apps.accounts.subadmin_access import sync_subadmin_access_profile
from apps.disclosures.models import (
    TenantDisclosureDocument,
    TenantDisclosureItem,
    TenantDisclosureVersion,
)
from apps.documents.models import DocumentCategory, FileAsset
from apps.people.models import PeopleProfile
from apps.public_site.models import ContentStatus, Notice, PublicNavigationItem, PublicPage
from apps.tenants.models import Tenant, TenantSettings
from apps.website_config.models import WebsiteConfig
from apps.website_config.models import (
    ContentTranslation,
    ContentVersion,
    FooterColumn,
    HomepageSection,
    PublicLinkGroup,
)
from tests.helpers import create_member


HOST_A = "abc.heiplatform.local"
HOST_B = "xyz.heiplatform.local"


class ProductionTenantApiIsolationTests(TestCase):
    """P2 regression tests for tenant-owned API object boundaries.

    These tests deliberately use direct IDs from a second institution. A valid
    authenticated user in tenant A must not be able to list, retrieve, update,
    or attach tenant B objects merely by guessing UUIDs.
    """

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
        cls.admin_a = create_member(cls.tenant_a, "admin-a-p2@example.com", "TENANT_ADMIN")
        cls.admin_b = create_member(cls.tenant_b, "admin-b-p2@example.com", "TENANT_ADMIN")

        cls.page_a = PublicPage.objects.create(
            tenant=cls.tenant_a,
            slug="about-abc",
            title="About ABC",
            status=ContentStatus.PUBLISHED,
        )
        cls.page_b = PublicPage.objects.create(
            tenant=cls.tenant_b,
            slug="about-xyz",
            title="About XYZ",
            status=ContentStatus.PUBLISHED,
        )
        cls.unassigned_page_a = PublicPage.objects.create(
            tenant=cls.tenant_a,
            slug="unassigned-iqac",
            title="Unassigned IQAC",
            page_type_key="iqac",
            structured_content={"overview": "Unassigned content"},
            status=ContentStatus.DRAFT,
        )
        cls.notice_a = Notice.objects.create(tenant=cls.tenant_a, title="ABC notice")
        cls.notice_b = Notice.objects.create(tenant=cls.tenant_b, title="XYZ notice")
        cls.department_a = Department.objects.create(
            tenant=cls.tenant_a,
            name="Physics",
            slug="physics",
            code="PHY",
        )
        cls.department_b = Department.objects.create(
            tenant=cls.tenant_b,
            name="Chemistry",
            slug="chemistry",
            code="CHEM",
        )
        cls.unassigned_department_a = Department.objects.create(
            tenant=cls.tenant_a,
            name="Botany",
            slug="botany",
            code="BOT",
        )
        cls.program_a = Program.objects.create(
            tenant=cls.tenant_a,
            department=cls.department_a,
            name="BSc Physics",
            code="BSC-PHY",
        )
        cls.unassigned_program_a = Program.objects.create(
            tenant=cls.tenant_a,
            department=cls.unassigned_department_a,
            name="BSc Botany",
            code="BSC-BOT",
        )
        cls.person_a = PeopleProfile.objects.create(
            tenant=cls.tenant_a,
            department=cls.department_a,
            full_name="Dr Assigned Physics",
            email="physics@example.edu",
            profile_type=PeopleProfile.ProfileType.FACULTY,
        )
        cls.unassigned_person_a = PeopleProfile.objects.create(
            tenant=cls.tenant_a,
            department=cls.unassigned_department_a,
            full_name="Dr Unassigned Botany",
            email="botany@example.edu",
            profile_type=PeopleProfile.ProfileType.FACULTY,
        )
        cls.fee_a = FeeStructure.objects.create(
            tenant=cls.tenant_a,
            program=cls.program_a,
            academic_year="2026-27",
            total_amount_inr="1000.00",
        )
        cls.unassigned_fee_a = FeeStructure.objects.create(
            tenant=cls.tenant_a,
            program=cls.unassigned_program_a,
            academic_year="2026-27",
            total_amount_inr="2000.00",
        )
        cls.category_a = DocumentCategory.objects.create(
            tenant=cls.tenant_a,
            key="abc-docs",
            name="ABC Documents",
        )
        cls.category_b = DocumentCategory.objects.create(
            tenant=cls.tenant_b,
            key="xyz-docs",
            name="XYZ Documents",
        )
        cls.asset_a = FileAsset.objects.create(
            tenant=cls.tenant_a,
            category=cls.category_a,
            uploaded_by=cls.admin_a,
            original_filename="abc.pdf",
            mime_type="application/pdf",
            size_bytes=123,
            visibility=FileAsset.Visibility.TENANT_PRIVATE,
            checksum="abc-checksum",
        )
        cls.asset_b = FileAsset.objects.create(
            tenant=cls.tenant_b,
            category=cls.category_b,
            uploaded_by=cls.admin_b,
            original_filename="xyz.pdf",
            mime_type="application/pdf",
            size_bytes=456,
            visibility=FileAsset.Visibility.TENANT_PRIVATE,
            checksum="xyz-checksum",
        )
        cls.public_asset_a = FileAsset.objects.create(
            tenant=cls.tenant_a,
            category=cls.category_a,
            uploaded_by=cls.admin_a,
            original_filename="abc-public.pdf",
            mime_type="application/pdf",
            size_bytes=321,
            visibility=FileAsset.Visibility.PUBLIC,
            storage_path="tenants/public/abc-public.pdf",
            checksum="abc-public-checksum",
        )
        cls.disclosure_item_a = TenantDisclosureItem.objects.get(
            tenant=cls.tenant_a,
            definition__code="UGC-A-07",
        )
        cls.disclosure_item_b = TenantDisclosureItem.objects.get(
            tenant=cls.tenant_b,
            definition__code="UGC-A-07",
        )
        cls.homepage_section_a = HomepageSection.objects.create(
            tenant=cls.tenant_a,
            section_key="hero-a",
            title="Hero A",
            section_type=HomepageSection.SectionType.HERO_SLIDER,
            sequence=1,
        )
        cls.homepage_section_b = HomepageSection.objects.create(
            tenant=cls.tenant_b,
            section_key="hero-b",
            title="Hero B",
            section_type=HomepageSection.SectionType.HERO_SLIDER,
            sequence=7,
        )
        cls.nav_a = PublicNavigationItem.objects.create(
            tenant=cls.tenant_a,
            label="ABC Home",
            url="/",
            link_type=PublicNavigationItem.LinkType.EXTERNAL_URL,
            sequence=1,
        )
        cls.nav_b = PublicNavigationItem.objects.create(
            tenant=cls.tenant_b,
            label="XYZ Home",
            url="/",
            link_type=PublicNavigationItem.LinkType.EXTERNAL_URL,
            sequence=1,
        )
        cls.footer_column_b = FooterColumn.objects.create(
            tenant=cls.tenant_b,
            title="XYZ Footer",
            sequence=1,
        )
        cls.quick_link_group_b = PublicLinkGroup.objects.create(
            tenant=cls.tenant_b,
            name="XYZ Links",
            area=PublicLinkGroup.Area.HOMEPAGE,
            sequence=1,
        )
        cls.version_page_a = ContentVersion.objects.create(
            tenant=cls.tenant_a,
            content_type="public_page",
            object_id=cls.page_a.id,
            version_number=1,
            snapshot={"title": "About ABC"},
            status="draft",
        )
        cls.version_unassigned_a = ContentVersion.objects.create(
            tenant=cls.tenant_a,
            content_type="public_page",
            object_id=cls.unassigned_page_a.id,
            version_number=1,
            snapshot={"title": "Unassigned IQAC"},
            status="draft",
        )
        cls.translation_page_a = ContentTranslation.objects.create(
            tenant=cls.tenant_a,
            content_type="public_page",
            object_id=cls.page_a.id,
            language_code="hi",
            translated_title="एबीसी परिचय",
            status="draft",
            version_number=1,
        )
        cls.translation_unassigned_a = ContentTranslation.objects.create(
            tenant=cls.tenant_a,
            content_type="public_page",
            object_id=cls.unassigned_page_a.id,
            language_code="hi",
            translated_title="असाइन नहीं",
            status="draft",
            version_number=1,
        )
        cls.selected_subadmin = User.objects.create_user(
            email="selected-page-p2@example.com",
            password="test-pass-12345",
            full_name="Selected Page P2",
        )
        cls.selected_membership = TenantUserMembership.objects.create(
            tenant=cls.tenant_a,
            user=cls.selected_subadmin,
            status=TenantUserMembership.Status.ACTIVE,
            membership_type=TenantUserMembership.MembershipType.STAFF,
        )
        cls.selected_profile = SubAdminAccessProfile.objects.create(
            tenant=cls.tenant_a,
            membership=cls.selected_membership,
            access_template_key="page_editor",
            area_keys=["pages", "media"],
            page_scope=SubAdminAccessProfile.PageScope.SELECTED,
            can_review=True,
            can_publish=True,
        )
        cls.selected_profile.page_assignments.add(cls.page_a)
        sync_subadmin_access_profile(cls.selected_profile)

        cls.department_subadmin = User.objects.create_user(
            email="department-scope-p2@example.com",
            password="test-pass-12345",
            full_name="Department Scope P2",
        )
        cls.department_membership = TenantUserMembership.objects.create(
            tenant=cls.tenant_a,
            user=cls.department_subadmin,
            status=TenantUserMembership.Status.ACTIVE,
            membership_type=TenantUserMembership.MembershipType.STAFF,
        )
        cls.department_profile = SubAdminAccessProfile.objects.create(
            tenant=cls.tenant_a,
            membership=cls.department_membership,
            access_template_key="department_manager",
            area_keys=["departments", "media"],
            page_scope=SubAdminAccessProfile.PageScope.SELECTED,
        )
        cls.department_profile.department_assignments.add(cls.department_a)
        sync_subadmin_access_profile(cls.department_profile)

    def _client(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_public_page_list_is_scoped_to_current_tenant(self):
        response = self._client(self.admin_a).get("/api/v1/public-pages/", HTTP_HOST=HOST_A)
        self.assertEqual(response.status_code, 200)
        titles = {row["title"] for row in response.data["results"]}
        self.assertIn("About ABC", titles)
        self.assertNotIn("About XYZ", titles)

    def test_public_page_direct_id_from_other_tenant_is_not_retrievable(self):
        response = self._client(self.admin_a).get(f"/api/v1/public-pages/{self.page_b.id}/", HTTP_HOST=HOST_A)
        self.assertEqual(response.status_code, 404)

    def test_notice_direct_id_from_other_tenant_is_not_retrievable(self):
        response = self._client(self.admin_a).get(f"/api/v1/notices/{self.notice_b.id}/", HTTP_HOST=HOST_A)
        self.assertEqual(response.status_code, 404)

    def test_department_direct_id_from_other_tenant_is_not_retrievable(self):
        response = self._client(self.admin_a).get(f"/api/v1/departments/{self.department_b.id}/", HTTP_HOST=HOST_A)
        self.assertEqual(response.status_code, 404)

    def test_document_direct_id_from_other_tenant_is_not_retrievable(self):
        response = self._client(self.admin_a).get(f"/api/v1/documents/{self.asset_b.id}/", HTTP_HOST=HOST_A)
        self.assertEqual(response.status_code, 404)

    def test_document_update_rejects_category_from_other_tenant(self):
        response = self._client(self.admin_a).patch(
            f"/api/v1/documents/{self.asset_a.id}/",
            {"category": str(self.category_b.id)},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 400)
        self.asset_a.refresh_from_db()
        self.assertEqual(self.asset_a.category_id, self.category_a.id)


    def test_disclosure_item_direct_id_from_other_tenant_is_not_retrievable(self):
        response = self._client(self.admin_a).get(
            f"/api/v1/disclosures/items/{self.disclosure_item_b.id}/",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 404)

    def test_disclosure_draft_document_attach_rejects_other_tenant_file(self):
        response = self._client(self.admin_a).post(
            f"/api/v1/disclosures/items/{self.disclosure_item_a.id}/draft/documents/",
            {"file_asset_id": str(self.asset_b.id), "document_label": "Blocked"},
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            TenantDisclosureDocument.objects.filter(
                tenant=self.tenant_a,
                file_asset=self.asset_b,
            ).exists()
        )

    def test_document_upload_rejects_category_from_other_tenant(self):
        response = self._client(self.admin_a).post(
            "/api/v1/documents/",
            {
                "file": SimpleUploadedFile(
                    "blocked-category.pdf",
                    b"%PDF-1.4 category isolation",
                    content_type="application/pdf",
                ),
                "category": str(self.category_b.id),
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("category", response.data)
        self.assertFalse(
            FileAsset.objects.filter(
                tenant=self.tenant_a,
                original_filename="blocked-category.pdf",
            ).exists()
        )

    def test_uploaded_storage_path_is_sanitized_and_tenant_scoped(self):
        response = self._client(self.admin_a).post(
            "/api/v1/documents/",
            {
                "file": SimpleUploadedFile(
                    "../private/secret-report.pdf",
                    b"%PDF-1.4 safe path",
                    content_type="application/pdf",
                ),
            },
            format="multipart",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 201, response.data)
        asset = FileAsset.objects.get(pk=response.data["id"])
        self.assertEqual(asset.tenant_id, self.tenant_a.id)
        self.assertTrue(asset.storage_path.startswith(f"tenants/{self.tenant_a.id}/private/{asset.id}/"))
        self.assertNotIn("..", asset.storage_path)
        self.assertNotIn("//", asset.storage_path)
        self.assertTrue(asset.storage_path.endswith("secret-report.pdf"))

    def test_public_disclosure_does_not_expose_private_current_version_documents(self):
        version = TenantDisclosureVersion.objects.create(
            tenant=self.tenant_a,
            item=self.disclosure_item_a,
            version_number=1,
            title="Annual Reports",
            content_body="Published disclosure with a private file that must stay hidden.",
            status=TenantDisclosureVersion.Status.PUBLISHED,
        )
        TenantDisclosureDocument.objects.create(
            tenant=self.tenant_a,
            version=version,
            file_asset=self.asset_a,
            document_label="Private Annual Report",
            is_primary=True,
        )
        self.disclosure_item_a.status = TenantDisclosureItem.Status.PUBLISHED
        self.disclosure_item_a.current_version = version
        self.disclosure_item_a.save(update_fields=["status", "current_version", "updated_at"])

        response = APIClient().get("/api/v1/public/abc/disclosures/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200, response.data)
        row = next(item for item in response.data["results"] if item["code"] == "UGC-A-07")
        self.assertEqual(row["documents"], [])
        self.assertNotIn("Private Annual Report", str(response.data))

    def test_public_disclosure_does_not_expose_unpublished_draft_items(self):
        draft = TenantDisclosureVersion.objects.create(
            tenant=self.tenant_a,
            item=self.disclosure_item_a,
            version_number=2,
            title="Draft Annual Report",
            content_body="Draft content should not be public.",
            status=TenantDisclosureVersion.Status.DRAFT,
        )
        self.disclosure_item_a.status = TenantDisclosureItem.Status.DRAFT
        self.disclosure_item_a.current_version = draft
        self.disclosure_item_a.save(update_fields=["status", "current_version", "updated_at"])

        response = APIClient().get("/api/v1/public/abc/disclosures/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200, response.data)
        codes = {item["code"] for item in response.data["results"]}
        self.assertNotIn("UGC-A-07", codes)
        self.assertNotIn("Draft content should not be public.", str(response.data))

    def test_audit_object_id_and_action_filters_remain_tenant_scoped(self):
        AuditLog.objects.create(
            tenant=self.tenant_a,
            actor_user=self.admin_a,
            action="document.uploaded",
            object_type="FileAsset",
            object_id=self.asset_a.id,
        )
        AuditLog.objects.create(
            tenant=self.tenant_b,
            actor_user=self.admin_b,
            action="document.deleted",
            object_type="FileAsset",
            object_id=self.asset_b.id,
        )

        direct_filter = self._client(self.admin_a).get(
            "/api/v1/audit-logs/",
            {"object_id": str(self.asset_b.id)},
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(direct_filter.status_code, 200, direct_filter.data)
        self.assertEqual(direct_filter.data["count"], 0)

        action_filter = self._client(self.admin_a).get(
            "/api/v1/audit-logs/",
            {"action": "document.deleted"},
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(action_filter.status_code, 200, action_filter.data)
        self.assertEqual(action_filter.data["count"], 0)

    def test_public_slug_lookup_does_not_cross_tenant(self):
        response = APIClient().get("/api/v1/public/abc/pages/about-xyz/")
        self.assertEqual(response.status_code, 404)

    def test_selected_page_subadmin_preview_publish_check_and_workflow_are_assignment_scoped(self):
        client = self._client(self.selected_subadmin)

        assigned_preview = client.get(f"/api/v1/website/pages/{self.page_a.id}/preview/", HTTP_HOST=HOST_A)
        self.assertEqual(assigned_preview.status_code, 200, assigned_preview.data)

        unassigned_preview = client.get(f"/api/v1/website/pages/{self.unassigned_page_a.id}/preview/", HTTP_HOST=HOST_A)
        self.assertEqual(unassigned_preview.status_code, 404)

        unassigned_check = client.get(f"/api/v1/website/pages/{self.unassigned_page_a.id}/publish-check/", HTTP_HOST=HOST_A)
        self.assertEqual(unassigned_check.status_code, 404)

        unassigned_workflow = client.post(
            f"/api/v1/website/pages/{self.unassigned_page_a.id}/workflow/",
            {"action": "submit_for_review"},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(unassigned_workflow.status_code, 404)

        unassigned_publish = client.post(
            f"/api/v1/website/pages/{self.unassigned_page_a.id}/publish/",
            {"change_summary": "Should not publish."},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(unassigned_publish.status_code, 404)

    def test_selected_page_subadmin_versions_are_assignment_scoped(self):
        response = self._client(self.selected_subadmin).get("/api/v1/website/versions/", HTTP_HOST=HOST_A)
        self.assertEqual(response.status_code, 200, response.data)
        rows = response.data.get("results", response.data) if isinstance(response.data, dict) else response.data
        object_ids = {row["object_id"] for row in rows}
        self.assertIn(str(self.page_a.id), object_ids)
        self.assertNotIn(str(self.unassigned_page_a.id), object_ids)

        direct_filter = self._client(self.selected_subadmin).get(
            f"/api/v1/website/versions/?object_id={self.unassigned_page_a.id}",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(direct_filter.status_code, 200, direct_filter.data)
        direct_rows = direct_filter.data.get("results", direct_filter.data) if isinstance(direct_filter.data, dict) else direct_filter.data
        self.assertEqual(len(direct_rows), 0)

    def test_selected_page_subadmin_translations_are_assignment_scoped(self):
        client = self._client(self.selected_subadmin)
        response = client.get("/api/v1/website/translations/", HTTP_HOST=HOST_A)
        self.assertEqual(response.status_code, 200, response.data)
        rows = response.data.get("results", response.data) if isinstance(response.data, dict) else response.data
        object_ids = {row["object_id"] for row in rows}
        self.assertIn(str(self.page_a.id), object_ids)
        self.assertNotIn(str(self.unassigned_page_a.id), object_ids)

        denied_detail = client.get(f"/api/v1/website/translations/{self.translation_unassigned_a.id}/", HTTP_HOST=HOST_A)
        self.assertEqual(denied_detail.status_code, 404)

        denied_create = client.post(
            "/api/v1/website/translations/",
            {
                "content_type": "public_page",
                "object_id": str(self.unassigned_page_a.id),
                "language_code": "hi",
                "translated_title": "Blocked",
                "version_number": 2,
            },
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(denied_create.status_code, 404)

    def test_master_admin_versions_and_translations_are_not_assignment_restricted(self):
        client = self._client(self.admin_a)
        versions = client.get("/api/v1/website/versions/", HTTP_HOST=HOST_A)
        self.assertEqual(versions.status_code, 200, versions.data)
        version_rows = versions.data.get("results", versions.data) if isinstance(versions.data, dict) else versions.data
        self.assertIn(str(self.unassigned_page_a.id), {row["object_id"] for row in version_rows})

        translations = client.get("/api/v1/website/translations/", HTTP_HOST=HOST_A)
        self.assertEqual(translations.status_code, 200, translations.data)
        translation_rows = translations.data.get("results", translations.data) if isinstance(translations.data, dict) else translations.data
        self.assertIn(str(self.unassigned_page_a.id), {row["object_id"] for row in translation_rows})

    def test_homepage_reorder_rejects_other_tenant_section_id(self):
        response = self._client(self.admin_a).post(
            "/api/v1/website/homepage-sections/reorder/",
            {"items": [{"id": str(self.homepage_section_b.id), "sequence": 1}]},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 404)
        self.homepage_section_b.refresh_from_db()
        self.assertEqual(self.homepage_section_b.sequence, 7)

    def test_navigation_reorder_rejects_other_tenant_parent_id(self):
        response = self._client(self.admin_a).post(
            "/api/v1/website/navigation/reorder/",
            {"items": [{"id": str(self.nav_a.id), "parent": str(self.nav_b.id), "sequence": 2}]},
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 404)
        self.nav_a.refresh_from_db()
        self.assertIsNone(self.nav_a.parent_id)

    def test_footer_link_create_rejects_other_tenant_column_id(self):
        response = self._client(self.admin_a).post(
            "/api/v1/website/footer-links/",
            {
                "column": str(self.footer_column_b.id),
                "label": "Blocked",
                "url": "https://example.edu",
                "link_type": "external_url",
            },
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("column", response.data)

    def test_quick_link_create_rejects_other_tenant_group_id(self):
        response = self._client(self.admin_a).post(
            "/api/v1/website/quick-links/",
            {
                "group": str(self.quick_link_group_b.id),
                "label": "Blocked",
                "url": "https://example.edu",
            },
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("group", response.data)

    def test_public_site_disabled_returns_predictable_404(self):
        TenantSettings.objects.update_or_create(
            tenant=self.tenant_a,
            defaults={"public_site_enabled": False},
        )

        response = APIClient().get("/api/v1/public/abc/site-config/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 404)
        self.assertIn("not publicly available", str(response.data).lower())

    def test_public_site_maintenance_returns_predictable_503(self):
        WebsiteConfig.objects.update_or_create(
            tenant=self.tenant_a,
            defaults={
                "site_title": "ABC University",
                "maintenance_mode": True,
                "maintenance_message": "Public site is under scheduled maintenance.",
            },
        )

        response = APIClient().get("/api/v1/public/abc/homepage/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 503)
        self.assertIn("scheduled maintenance", str(response.data).lower())

    def test_public_disclosures_respect_site_maintenance(self):
        WebsiteConfig.objects.update_or_create(
            tenant=self.tenant_a,
            defaults={
                "site_title": "ABC University",
                "maintenance_mode": True,
                "maintenance_message": "Disclosure site is temporarily offline.",
            },
        )

        response = APIClient().get("/api/v1/public/abc/disclosures/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 503)
        self.assertIn("temporarily offline", str(response.data).lower())

    def test_suspended_tenant_public_slug_is_not_available(self):
        self.tenant_a.status = Tenant.Status.SUSPENDED
        self.tenant_a.save(update_fields=["status", "updated_at"])

        response = APIClient().get("/api/v1/public/abc/pages/about-abc/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 404)

    def test_public_notice_file_url_requires_public_asset_visibility(self):
        private_notice = Notice.objects.create(
            tenant=self.tenant_a,
            title="Private attachment notice",
            status=ContentStatus.PUBLISHED,
            file_asset=self.asset_a,
        )
        public_notice = Notice.objects.create(
            tenant=self.tenant_a,
            title="Public attachment notice",
            status=ContentStatus.PUBLISHED,
            file_asset=self.public_asset_a,
        )

        response = APIClient().get("/api/v1/public/abc/notices/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200, response.data)
        rows = {row["title"]: row for row in response.data["results"]}
        self.assertEqual(rows[private_notice.title]["file_url"], "")
        self.assertEqual(rows[public_notice.title]["file_url"], self.public_asset_a.public_url)

    def test_department_scoped_subadmin_lists_only_assigned_departments(self):
        response = self._client(self.department_subadmin).get("/api/v1/departments/", HTTP_HOST=HOST_A)

        self.assertEqual(response.status_code, 200, response.data)
        rows = response.data.get("results", response.data) if isinstance(response.data, dict) else response.data
        names = {row["name"] for row in rows}
        self.assertIn("Physics", names)
        self.assertNotIn("Botany", names)

    def test_department_scoped_subadmin_cannot_access_unassigned_department_by_id(self):
        response = self._client(self.department_subadmin).get(
            f"/api/v1/departments/{self.unassigned_department_a.id}/",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 404)

    def test_department_scoped_subadmin_cannot_create_new_department(self):
        response = self._client(self.department_subadmin).post(
            "/api/v1/departments/",
            {"name": "Blocked New Department", "slug": "blocked-new-department"},
            format="json",
            HTTP_HOST=HOST_A,
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Department.objects.filter(tenant=self.tenant_a, slug="blocked-new-department").exists())

    def test_department_scoped_subadmin_programs_are_assignment_scoped(self):
        client = self._client(self.department_subadmin)
        list_response = client.get("/api/v1/programs/", HTTP_HOST=HOST_A)
        self.assertEqual(list_response.status_code, 200, list_response.data)
        rows = list_response.data.get("results", list_response.data) if isinstance(list_response.data, dict) else list_response.data
        codes = {row["code"] for row in rows}
        self.assertIn("BSC-PHY", codes)
        self.assertNotIn("BSC-BOT", codes)

        direct_response = client.get(f"/api/v1/programs/{self.unassigned_program_a.id}/", HTTP_HOST=HOST_A)
        self.assertEqual(direct_response.status_code, 404)

        create_response = client.post(
            "/api/v1/programs/",
            {
                "department": str(self.unassigned_department_a.id),
                "name": "Blocked Programme",
                "code": "BLOCKED-PROG",
                "level": "ug",
                "mode": "regular",
            },
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(create_response.status_code, 403)
        self.assertFalse(Program.objects.filter(tenant=self.tenant_a, code="BLOCKED-PROG").exists())

    def test_department_scoped_subadmin_people_are_assignment_scoped(self):
        client = self._client(self.department_subadmin)
        list_response = client.get("/api/v1/people/", HTTP_HOST=HOST_A)
        self.assertEqual(list_response.status_code, 200, list_response.data)
        rows = list_response.data.get("results", list_response.data) if isinstance(list_response.data, dict) else list_response.data
        names = {row["full_name"] for row in rows}
        self.assertIn("Dr Assigned Physics", names)
        self.assertNotIn("Dr Unassigned Botany", names)

        direct_response = client.get(f"/api/v1/people/{self.unassigned_person_a.id}/", HTTP_HOST=HOST_A)
        self.assertEqual(direct_response.status_code, 404)

        create_response = client.post(
            "/api/v1/people/",
            {
                "department": str(self.unassigned_department_a.id),
                "full_name": "Blocked Botany Person",
                "email": "blocked-botany@example.edu",
                "profile_type": "faculty",
                "status": "active",
            },
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(create_response.status_code, 403)
        self.assertFalse(PeopleProfile.objects.filter(tenant=self.tenant_a, email="blocked-botany@example.edu").exists())

    def test_department_scoped_subadmin_fee_structures_are_assignment_scoped(self):
        client = self._client(self.department_subadmin)
        list_response = client.get("/api/v1/fee-structures/", HTTP_HOST=HOST_A)
        self.assertEqual(list_response.status_code, 200, list_response.data)
        rows = list_response.data.get("results", list_response.data) if isinstance(list_response.data, dict) else list_response.data
        programme_codes = {row["program_code"] for row in rows}
        self.assertIn("BSC-PHY", programme_codes)
        self.assertNotIn("BSC-BOT", programme_codes)

        direct_response = client.get(f"/api/v1/fee-structures/{self.unassigned_fee_a.id}/", HTTP_HOST=HOST_A)
        self.assertEqual(direct_response.status_code, 404)

        create_response = client.post(
            "/api/v1/fee-structures/",
            {
                "program": str(self.unassigned_program_a.id),
                "academic_year": "2027-28",
                "components": [],
                "total_amount_inr": "3000.00",
                "notes": "Blocked",
            },
            format="json",
            HTTP_HOST=HOST_A,
        )
        self.assertEqual(create_response.status_code, 403)
        self.assertFalse(
            FeeStructure.objects.filter(
                tenant=self.tenant_a,
                program=self.unassigned_program_a,
                academic_year="2027-28",
            ).exists()
        )
