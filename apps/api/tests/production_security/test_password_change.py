from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.tenants.models import Tenant, TenantOnboardingProfile


class PasswordChangeTests(APITestCase):
    def setUp(self):
        # Platform staff user
        self.staff_user = User.objects.create_user(
            email="staff@example.com",
            password="old-staff-password123",
            full_name="Platform Staff",
            is_platform_staff=True,
        )
        # Normal tenant admin user
        self.admin_user = User.objects.create_user(
            email="admin@example.com",
            password="old-admin-password123",
            full_name="Tenant Admin",
        )
        # Tenant
        self.tenant = Tenant.objects.create(
            name="Test University",
            slug="test-uni",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        # Onboarding profile linking tenant to admin email
        self.profile = TenantOnboardingProfile.objects.create(
            tenant=self.tenant,
            primary_admin_email="admin@example.com",
            onboarding_mode=TenantOnboardingProfile.OnboardingMode.PLATFORM_ASSISTED,
        )

    def test_self_service_password_change_success(self):
        self.client.force_authenticate(user=self.admin_user)
        url = reverse("auth-password-change")
        data = {
            "old_password": "old-admin-password123",
            "new_password": "new-admin-password123",
        }
        initial_session_version = self.admin_user.session_version

        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        # Verify password updated in DB
        self.admin_user.refresh_from_db()
        self.assertTrue(self.admin_user.check_password("new-admin-password123"))
        # Verify session version bumped
        self.assertGreater(self.admin_user.session_version, initial_session_version)

    def test_self_service_password_change_invalid_old_password(self):
        self.client.force_authenticate(user=self.admin_user)
        url = reverse("auth-password-change")
        data = {
            "old_password": "wrong-old-password",
            "new_password": "new-admin-password123",
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("old_password", response.data)

    def test_platform_change_tenant_admin_password_success(self):
        self.client.force_authenticate(user=self.staff_user)
        url = reverse(
            "platform-tenant-admin-password-change",
            kwargs={"tenant_slug": self.tenant.slug},
        )
        data = {"new_password": "new-admin-password123"}
        initial_session_version = self.admin_user.session_version

        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.admin_user.refresh_from_db()
        self.assertTrue(self.admin_user.check_password("new-admin-password123"))
        self.assertGreater(self.admin_user.session_version, initial_session_version)

    def test_platform_change_tenant_admin_password_unauthorized(self):
        # Authenticate as normal tenant user (not platform staff)
        self.client.force_authenticate(user=self.admin_user)
        url = reverse(
            "platform-tenant-admin-password-change",
            kwargs={"tenant_slug": self.tenant.slug},
        )
        data = {"new_password": "new-admin-password123"}

        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
