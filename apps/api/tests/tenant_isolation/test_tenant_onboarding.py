from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import TenantUserMembership, User
from apps.public_site.models import PublicNavigationItem
from apps.tenants.models import Tenant


class TenantOnboardingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.platform_user = User.objects.create_superuser(
            email="platform@example.com",
            password="test-pass-12345",
            full_name="Platform Owner",
        )

    def test_platform_staff_can_onboard_institution_with_master_admin(self):
        client = APIClient()
        client.force_authenticate(self.platform_user)
        response = client.post(
            "/api/v1/platform/tenants/onboard/",
            {
                "name": "ABC University",
                "short_name": "ABC",
                "slug": "abc",
                "institution_type": "university",
                "primary_email": "info@abc.edu",
                "admin_full_name": "Vice Chancellor",
                "admin_email": "vc@abc.edu",
                "admin_password": "test-pass-12345",
                "preset_key": "university_classic",
                "admin_access_code": "TEST-CODE-123",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        tenant = Tenant.objects.get(slug="abc")
        self.assertEqual(tenant.status, Tenant.Status.ACTIVE)
        membership = TenantUserMembership.objects.get(tenant=tenant, user__email="vc@abc.edu")
        self.assertEqual(membership.designation, "Master Admin")
        self.assertTrue(PublicNavigationItem.objects.filter(tenant=tenant).exists())
