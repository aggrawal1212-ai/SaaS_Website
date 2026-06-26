from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import TenantUserMembership, User
from apps.rbac.models import MembershipRole, Role
from apps.tenants.models import Tenant


class L8InstitutionMembershipSelectionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)
        cls.admin_role = Role.objects.get(code="TENANT_ADMIN", tenant__isnull=True)
        cls.user = User.objects.create_user(
            email="multi-head@example.edu",
            password="Demo@12345",
            full_name="Multi Institution Head",
        )
        cls.tenant_a = Tenant.objects.create(
            name="First Local Institution",
            short_name="FLI",
            slug="first-local-institution",
            institution_type="state_university",
            status=Tenant.Status.ACTIVE,
        )
        cls.tenant_b = Tenant.objects.create(
            name="Second Local Institution",
            short_name="SLI",
            slug="second-local-institution",
            institution_type="government_college",
            status=Tenant.Status.ACTIVE,
        )
        for tenant in (cls.tenant_a, cls.tenant_b):
            membership = TenantUserMembership.objects.create(
                tenant=tenant,
                user=cls.user,
                status=TenantUserMembership.Status.ACTIVE,
                designation="Master Admin",
                membership_type=TenantUserMembership.MembershipType.ADMIN,
            )
            MembershipRole.objects.create(membership=membership, role=cls.admin_role)

    def test_multi_institution_user_can_select_current_tenant_with_header(self):
        client = APIClient()
        client.force_authenticate(self.user)

        response = client.get("/api/v1/auth/me/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIsNone(response.data["current_tenant"])
        self.assertEqual(len(response.data["memberships"]), 2)

        response = client.get("/api/v1/auth/me/", HTTP_X_TENANT_SLUG=self.tenant_b.slug)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["current_tenant"]["slug"], self.tenant_b.slug)
        self.assertIn("website.view", response.data["permissions"])

    def test_multi_institution_user_cannot_select_unassigned_tenant_with_header(self):
        unassigned = Tenant.objects.create(
            name="Unassigned Local Institution",
            short_name="ULI",
            slug="unassigned-local-institution",
            institution_type="private_college",
            status=Tenant.Status.ACTIVE,
        )
        client = APIClient()
        client.force_authenticate(self.user)
        response = client.get("/api/v1/auth/me/", HTTP_X_TENANT_SLUG=unassigned.slug)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIsNone(response.data["current_tenant"])
