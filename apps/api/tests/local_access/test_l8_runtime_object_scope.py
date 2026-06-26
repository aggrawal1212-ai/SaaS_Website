from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import TenantUserMembership, User
from apps.documents.models import FileAsset
from apps.public_site.models import ContentStatus, GalleryAlbum, GalleryImage, PublicPage
from apps.rbac.models import MembershipRole, Role
from apps.tenants.models import Tenant, TenantOnboardingProfile


def _response_rows(data):
    """Return list rows for plain-list or paginated/enveloped DRF responses."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("results", "items", "data"):
            value = data.get(key)
            if isinstance(value, list):
                return value
    return []


class L8RuntimeObjectScopeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)

    def _tenant_admin_context(self, *, slug="l8-scope"):
        tenant = Tenant.objects.create(
            name=f"{slug} Institution",
            short_name="L8S",
            slug=slug,
            institution_type="state_university",
            status=Tenant.Status.ACTIVE,
            primary_email=f"info@{slug}.example.edu",
        )
        TenantOnboardingProfile.objects.create(
            tenant=tenant,
            primary_admin_email=f"admin@{slug}.example.edu",
            selected_feature_codes=["ADMISSIONS", "ACCREDITATION"],
        )
        admin = User.objects.create_user(
            email=f"admin@{slug}.example.edu",
            password="test-pass-12345",
            full_name="Institution Admin",
        )
        membership = TenantUserMembership.objects.create(
            tenant=tenant,
            user=admin,
            status=TenantUserMembership.Status.ACTIVE,
            membership_type=TenantUserMembership.MembershipType.ADMIN,
        )
        MembershipRole.objects.create(membership=membership, role=Role.objects.get(code="TENANT_ADMIN", tenant__isnull=True))
        client = APIClient()
        client.force_authenticate(admin)
        client.defaults["HTTP_X_TENANT_SLUG"] = tenant.slug
        return tenant, admin, client

    def _asset(self, tenant, filename, *, uploaded_by=None):
        return FileAsset.objects.create(
            tenant=tenant,
            uploaded_by=uploaded_by,
            original_filename=filename,
            mime_type="application/pdf",
            size_bytes=128,
            visibility=FileAsset.Visibility.TENANT_PRIVATE,
            metadata={"asset_type": "document"},
        )

    def _create_page_subadmin(self, client, page):
        response = client.post(
            "/api/v1/users/sub-admin-access/",
            {
                "email": "page-scope@example.edu",
                "full_name": "Page Scope",
                "password": "test-pass-12345",
                "designation": "Page coordinator",
                "access_template_key": "page_editor",
                "area_keys": ["pages", "media"],
                "page_scope": "selected_pages",
                "page_ids": [str(page.id)],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        return User.objects.get(email="page-scope@example.edu")

    def _auth_client(self, user, tenant):
        client = APIClient()
        client.force_authenticate(user)
        client.defaults["HTTP_X_TENANT_SLUG"] = tenant.slug
        return client

    def test_selected_page_subadmin_sees_only_assigned_website_page(self):
        tenant, _admin, admin_client = self._tenant_admin_context(slug="l8-scope-pages")
        assigned = PublicPage.objects.create(tenant=tenant, slug="assigned", title="Assigned", page_type_key="generic_page", status=ContentStatus.DRAFT)
        other = PublicPage.objects.create(tenant=tenant, slug="other", title="Other", page_type_key="generic_page", status=ContentStatus.DRAFT)
        sub_user = self._create_page_subadmin(admin_client, assigned)
        client = self._auth_client(sub_user, tenant)

        response = client.get("/api/v1/website/pages/")
        self.assertEqual(response.status_code, 200, response.data)
        ids = {row["id"] for row in _response_rows(response.data)}
        self.assertIn(str(assigned.id), ids)
        self.assertNotIn(str(other.id), ids)

        response = client.patch(f"/api/v1/website/pages/{other.id}/", {"title": "Changed"}, format="json")
        self.assertEqual(response.status_code, 404)

    def test_selected_page_subadmin_document_list_is_restricted_to_assigned_page_assets(self):
        tenant, _admin, admin_client = self._tenant_admin_context(slug="l8-scope-docs")
        assigned_asset = self._asset(tenant, "assigned-prospectus.pdf")
        other_asset = self._asset(tenant, "other-policy.pdf")
        assigned = PublicPage.objects.create(
            tenant=tenant,
            slug="assigned",
            title="Assigned",
            page_type_key="generic_page",
            status=ContentStatus.DRAFT,
            structured_content={"document_asset_id": str(assigned_asset.id)},
        )
        sub_user = self._create_page_subadmin(admin_client, assigned)
        client = self._auth_client(sub_user, tenant)

        response = client.get("/api/v1/documents/")
        self.assertEqual(response.status_code, 200, response.data)
        ids = {row["id"] for row in _response_rows(response.data)}
        self.assertIn(str(assigned_asset.id), ids)
        self.assertNotIn(str(other_asset.id), ids)

        response = client.get(f"/api/v1/documents/{other_asset.id}/")
        self.assertEqual(response.status_code, 404)

    def test_gallery_manager_can_access_gallery_objects_but_page_editor_cannot(self):
        tenant, _admin, admin_client = self._tenant_admin_context(slug="l8-scope-gallery")
        image_asset = self._asset(tenant, "gallery.svg")
        album = GalleryAlbum.objects.create(tenant=tenant, title="Campus", slug="campus", status=ContentStatus.DRAFT)
        GalleryImage.objects.create(tenant=tenant, album=album, file_asset=image_asset, caption="Campus")
        page = PublicPage.objects.create(tenant=tenant, slug="assigned", title="Assigned", page_type_key="generic_page", status=ContentStatus.DRAFT)
        page_user = self._create_page_subadmin(admin_client, page)
        page_client = self._auth_client(page_user, tenant)
        self.assertEqual(page_client.get("/api/v1/gallery/albums/").status_code, 403)

        response = admin_client.post(
            "/api/v1/users/sub-admin-access/",
            {
                "email": "gallery-scope@example.edu",
                "full_name": "Gallery Scope",
                "password": "test-pass-12345",
                "designation": "Gallery coordinator",
                "access_template_key": "media_manager",
                "area_keys": ["media", "gallery"],
                "page_scope": "none",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        gallery_user = User.objects.get(email="gallery-scope@example.edu")
        gallery_client = self._auth_client(gallery_user, tenant)
        response = gallery_client.get("/api/v1/gallery/albums/")
        self.assertEqual(response.status_code, 200, response.data)
        ids = {row["id"] for row in _response_rows(response.data)}
        self.assertIn(str(album.id), ids)
