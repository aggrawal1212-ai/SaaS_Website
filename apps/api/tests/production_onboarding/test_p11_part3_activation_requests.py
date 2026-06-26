from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.tenants.models import Tenant, TenantActivationRequest, TenantOnboardingProfile
from apps.tenants.onboarding import (
    create_activation_request,
    get_activation_request_public_status,
    platform_activation_request_overview,
    update_activation_request_lifecycle,
)


@override_settings(SELF_SERVICE_TENANT_SIGNUP_ENABLED=True, TENANT_ACTIVATION_STATUS_TOKEN_SALT="test-token-salt")
class P11ActivationRequestTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform", verbosity=0)
        cls.platform_user = User.objects.create_superuser(
            email="platform-p11p3@example.com",
            password="test-pass-12345",
            full_name="Platform P11P3",
        )

    def test_public_activation_request_creates_review_record_without_tenant(self):
        client = APIClient()
        response = client.post(
            "/api/v1/public/onboarding/activation-requests/",
            {
                "institution_name": "Self Service College",
                "institution_type": "college",
                "preferred_slug": "self-service-college",
                "city": "Chhatarpur",
                "state": "Madhya Pradesh",
                "contact_name": "Request Owner",
                "contact_designation": "Principal",
                "contact_email": "owner@example.edu",
                "contact_phone": "9999999999",
                "message": "Please activate our institution.",
                "consent_contact": True,
                "consent_terms": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 202)
        self.assertTrue(response.data["accepted"])
        self.assertIn("status_lookup_token", response.data)
        self.assertFalse(Tenant.objects.filter(slug="self-service-college").exists())
        item = TenantActivationRequest.objects.get(public_reference=response.data["public_reference"])
        self.assertEqual(item.contact_email, "owner@example.edu")
        self.assertTrue(item.contact_email_hash)
        self.assertTrue(item.status_lookup_token_hash)

    def test_public_status_lookup_requires_reference_and_token(self):
        created = create_activation_request(
            {
                "institution_name": "Lookup College",
                "institution_type": "college",
                "preferred_slug": "lookup-college",
                "contact_name": "Lookup Owner",
                "contact_email": "lookup@example.edu",
                "consent_contact": True,
                "consent_terms": True,
            }
        )
        payload = get_activation_request_public_status(
            public_reference=created["public_reference"],
            lookup_token=created["status_lookup_token"],
        )
        self.assertEqual(payload["public_reference"], created["public_reference"])
        self.assertEqual(payload["contact_email"], "lo***@example.edu")
        with self.assertRaises(ValueError):
            get_activation_request_public_status(public_reference=created["public_reference"], lookup_token="wrong")

    def test_platform_can_review_and_link_to_existing_tenant(self):
        created = create_activation_request(
            {
                "institution_name": "Link College",
                "institution_type": "college",
                "preferred_slug": "link-college",
                "contact_name": "Link Owner",
                "contact_email": "link@example.edu",
                "contact_phone": "1111111111",
                "consent_contact": True,
                "consent_terms": True,
            }
        )
        item = TenantActivationRequest.objects.get(public_reference=created["public_reference"])
        approved = update_activation_request_lifecycle(item, action="approve", actor=self.platform_user, notes="Eligible for onboarding.")
        self.assertEqual(approved["status"], TenantActivationRequest.Status.APPROVED)
        tenant = Tenant.objects.create(
            name="Link College",
            slug="link-college",
            institution_type=Tenant.InstitutionType.COLLEGE,
            status=Tenant.Status.ONBOARDING,
            primary_email="link@example.edu",
        )
        linked = update_activation_request_lifecycle(item, action="link_tenant", actor=self.platform_user, tenant_slug=tenant.slug)
        self.assertEqual(linked["status"], TenantActivationRequest.Status.CONVERTED)
        item.refresh_from_db()
        self.assertEqual(item.converted_tenant, tenant)
        profile = TenantOnboardingProfile.objects.get(tenant=tenant)
        self.assertEqual(profile.onboarding_mode, TenantOnboardingProfile.OnboardingMode.SELF_SERVICE)
        self.assertEqual(profile.requested_by_email, "link@example.edu")

    def test_platform_activation_request_apis(self):
        create_activation_request(
            {
                "institution_name": "API Request University",
                "institution_type": "university",
                "preferred_slug": "api-request-university",
                "contact_name": "API Owner",
                "contact_email": "api-owner@example.edu",
                "consent_contact": True,
                "consent_terms": True,
            }
        )
        overview = platform_activation_request_overview(limit=10)
        self.assertGreaterEqual(overview["summary"]["total"], 1)

        client = APIClient()
        client.force_authenticate(self.platform_user)
        list_response = client.get("/api/v1/platform/tenants/activation-requests/")
        self.assertEqual(list_response.status_code, 200)
        request_id = list_response.data["requests"][0]["id"]
        action_response = client.post(
            f"/api/v1/platform/tenants/activation-requests/{request_id}/action/",
            {"action": "shortlist", "notes": "Looks valid."},
            format="json",
        )
        self.assertEqual(action_response.status_code, 200)
        self.assertEqual(action_response.data["status"], TenantActivationRequest.Status.SHORTLISTED)

    def test_honeypot_does_not_create_record(self):
        response = create_activation_request(
            {
                "institution_name": "Bot College",
                "contact_name": "Bot",
                "contact_email": "bot@example.edu",
                "consent_contact": True,
                "consent_terms": True,
                "honeypot": "filled",
            }
        )
        self.assertTrue(response["accepted"])
        self.assertFalse(response["created"])
        self.assertFalse(TenantActivationRequest.objects.filter(institution_name="Bot College").exists())
