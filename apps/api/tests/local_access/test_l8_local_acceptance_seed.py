from django.core.management import call_command
from django.test import TestCase

from apps.accounts.models import TenantUserMembership, User
from apps.core.staging_smoke import staging_smoke_dataset_payload
from apps.rbac.models import MembershipRole
from apps.tenants.models import Tenant


class L8LocalAcceptanceSeedTests(TestCase):
    def test_seed_local_acceptance_creates_platform_and_tenant_e2e_users(self):
        call_command("seed_local_acceptance", verbosity=0)

        platform_user = User.objects.get(email="platform-admin@example.com")
        self.assertTrue(platform_user.check_password("Demo@12345"))
        self.assertTrue(platform_user.is_active)
        self.assertTrue(platform_user.is_staff)
        self.assertTrue(platform_user.is_platform_staff)
        self.assertTrue(platform_user.is_superuser)

        tenant = Tenant.objects.get(slug="demo")
        tenant_user = User.objects.get(email="demo-admin@example.com")
        self.assertTrue(tenant_user.check_password("Demo@12345"))
        self.assertTrue(tenant_user.is_active)
        self.assertFalse(tenant_user.is_platform_staff)
        self.assertFalse(tenant_user.is_superuser)

        membership = TenantUserMembership.objects.get(tenant=tenant, user=tenant_user)
        self.assertEqual(membership.status, TenantUserMembership.Status.ACTIVE)
        self.assertTrue(
            MembershipRole.objects.filter(
                membership=membership,
                role__code="TENANT_ADMIN",
                role__tenant__isnull=True,
            ).exists()
        )
        self.assertFalse(tenant.onboarding_profile.login_access_code_required)
        self.assertEqual(tenant.onboarding_profile.login_access_code_hash, "")

    def test_staging_smoke_payload_separates_platform_and_tenant_e2e_users(self):
        call_command("seed_local_acceptance", verbosity=0)
        payload = staging_smoke_dataset_payload(tenant_slug="demo", include_counts=False)
        self.assertEqual(payload["recommended_environment"]["E2E_ADMIN_EMAIL"], "platform-admin@example.com")
        self.assertEqual(payload["recommended_environment"]["E2E_TENANT_ADMIN_EMAIL"], "demo-admin@example.com")
        self.assertEqual(payload["credentials"]["platform_admin_email"], "platform-admin@example.com")
        self.assertEqual(payload["credentials"]["tenant_admin_email"], "demo-admin@example.com")
