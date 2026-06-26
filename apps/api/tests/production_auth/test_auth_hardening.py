import re

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.auth_security import get_security_state
from apps.accounts.models import AccountLifecycleToken, LoginSecurityState, TenantUserMembership, User, UserTwoFactorDevice
from apps.accounts.two_factor import totp_code
from apps.audit.models import AuditLog
from apps.tenants.models import Tenant
from tests.helpers import create_member

HOST = "abc.heiplatform.local"


@override_settings(
    AUTH_LOGIN_FAILURE_LIMIT=2,
    AUTH_LOGIN_LOCKOUT_MINUTES=30,
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    FRONTEND_BASE_URL="http://localhost:3001",
)
class AuthenticationHardeningTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.user = create_member(cls.tenant, "auth-admin@example.com", "TENANT_ADMIN")
        cls.user.set_password("StrongPass@12345")
        cls.user.save(update_fields=["password"])

    def setUp(self):
        self.client = APIClient()
        mail.outbox = []

    def test_failed_login_attempts_lock_account_temporarily(self):
        for _ in range(2):
            response = self.client.post(
                "/api/v1/auth/login/",
                {"email": "auth-admin@example.com", "password": "WrongPass@12345"},
                format="json",
                HTTP_HOST=HOST,
            )
            self.assertEqual(response.status_code, 401)

        state = get_security_state("auth-admin@example.com")
        self.assertIsNotNone(state)
        self.assertEqual(state.failed_attempts, 2)
        self.assertIsNotNone(state.locked_until)

        locked_response = self.client.post(
            "/api/v1/auth/login/",
            {"email": "auth-admin@example.com", "password": "StrongPass@12345"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(locked_response.status_code, 401)
        self.assertIn("Too many failed login attempts", str(locked_response.data["detail"]))
        self.assertTrue(AuditLog.objects.filter(action="auth.login_failed").exists())

    def test_successful_login_clears_failed_attempts_and_is_audited(self):
        self.client.post(
            "/api/v1/auth/login/",
            {"email": "auth-admin@example.com", "password": "WrongPass@12345"},
            format="json",
            HTTP_HOST=HOST,
        )
        response = self.client.post(
            "/api/v1/auth/login/",
            {"email": "auth-admin@example.com", "password": "StrongPass@12345"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn("access", response.data)
        state = get_security_state("auth-admin@example.com")
        self.assertEqual(state.failed_attempts, 0)
        self.assertIsNone(state.locked_until)
        self.assertTrue(AuditLog.objects.filter(action="auth.login_success", actor_user=self.user).exists())

    def test_password_reset_request_is_non_enumerating_for_unknown_email(self):
        response = self.client.post(
            "/api/v1/auth/password-reset/request/",
            {"email": "missing@example.com"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(len(mail.outbox), 0)
        self.assertTrue(AuditLog.objects.filter(action="auth.password_reset_requested_unknown_email").exists())

    def test_password_reset_confirm_sets_new_password_and_clears_lockout(self):
        # Create an existing lockout state to verify the reset flow clears it.
        for _ in range(2):
            self.client.post(
                "/api/v1/auth/login/",
                {"email": "auth-admin@example.com", "password": "WrongPass@12345"},
                format="json",
                HTTP_HOST=HOST,
            )
        self.assertIsNotNone(get_security_state("auth-admin@example.com").locked_until)

        request_response = self.client.post(
            "/api/v1/auth/password-reset/request/",
            {"email": "auth-admin@example.com"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(request_response.status_code, 204)
        self.assertEqual(len(mail.outbox), 1)
        match = re.search(r"uid=([^&\s]+)&token=([^\s]+)", mail.outbox[0].body)
        self.assertIsNotNone(match, mail.outbox[0].body)
        uid, token = match.groups()

        confirm_response = self.client.post(
            "/api/v1/auth/password-reset/confirm/",
            {"uid": uid, "token": token, "new_password": "NewStrongPass@12345"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(confirm_response.status_code, 204, confirm_response.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("NewStrongPass@12345"))
        state = get_security_state("auth-admin@example.com")
        self.assertEqual(state.failed_attempts, 0)
        self.assertIsNone(state.locked_until)
        self.assertTrue(AuditLog.objects.filter(action="auth.password_reset_confirmed", object_id=self.user.id).exists())

    def test_password_reset_rejects_invalid_token(self):
        response = self.client.post(
            "/api/v1/auth/password-reset/confirm/",
            {"uid": "invalid", "token": "bad-token", "new_password": "NewStrongPass@12345"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 400)

    def test_removed_membership_user_can_login_but_has_no_active_tenant_permissions(self):
        membership = TenantUserMembership.objects.get(user=self.user, tenant=self.tenant)
        membership.status = TenantUserMembership.Status.REMOVED
        membership.save(update_fields=["status", "updated_at"])
        response = self.client.post(
            "/api/v1/auth/login/",
            {"email": "auth-admin@example.com", "password": "StrongPass@12345"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 200, response.data)
        auth_client = APIClient()
        auth_client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        me = auth_client.get("/api/v1/auth/me/", HTTP_HOST=HOST)
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["permissions"], [])
        self.assertEqual(me.data["memberships"], [])


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    FRONTEND_BASE_URL="http://localhost:3001",
    AUTH_INVITATION_EXPIRY_DAYS=7,
    AUTH_EMAIL_VERIFICATION_EXPIRY_DAYS=3,
)
class InvitationAndVerificationHardeningTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.other_tenant = Tenant.objects.create(
            name="XYZ College",
            slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "invite-admin@example.com", "TENANT_ADMIN")
        cls.admin.set_password("StrongPass@12345")
        cls.admin.save(update_fields=["password"])
        cls.invited_user = User.objects.create_user(
            email="new-subadmin@example.com",
            password="Temporary@12345",
            full_name="New Subadmin",
        )
        cls.invited_user.set_unusable_password()
        cls.invited_user.save(update_fields=["password"])
        cls.invited_membership = TenantUserMembership.objects.create(
            tenant=cls.tenant,
            user=cls.invited_user,
            status=TenantUserMembership.Status.INVITED,
            membership_type=TenantUserMembership.MembershipType.STAFF,
        )
        cls.other_user = User.objects.create_user(
            email="other-invite@example.com",
            password="Temporary@12345",
            full_name="Other User",
        )
        cls.other_membership = TenantUserMembership.objects.create(
            tenant=cls.other_tenant,
            user=cls.other_user,
            status=TenantUserMembership.Status.INVITED,
            membership_type=TenantUserMembership.MembershipType.STAFF,
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        mail.outbox = []

    def test_membership_invitation_send_creates_hashed_one_time_token(self):
        response = self.client.post(
            f"/api/v1/users/{self.invited_membership.id}/send-invitation/",
            {},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 204, response.data)
        self.assertEqual(len(mail.outbox), 1)
        match = re.search(r"accept-invite\?token=([^\s]+)", mail.outbox[0].body)
        self.assertIsNotNone(match, mail.outbox[0].body)
        raw_token = match.group(1)
        token = AccountLifecycleToken.objects.get(purpose=AccountLifecycleToken.Purpose.MEMBERSHIP_INVITE)
        self.assertNotEqual(token.token_hash, raw_token)
        self.assertEqual(token.status, AccountLifecycleToken.Status.PENDING)
        self.assertEqual(token.membership, self.invited_membership)
        self.assertTrue(AuditLog.objects.filter(action="auth.invitation_sent", object_id=self.invited_membership.id).exists())

    def test_membership_invitation_resend_revokes_previous_pending_token(self):
        self.client.post(f"/api/v1/users/{self.invited_membership.id}/send-invitation/", {}, format="json", HTTP_HOST=HOST)
        self.client.post(f"/api/v1/users/{self.invited_membership.id}/send-invitation/", {}, format="json", HTTP_HOST=HOST)
        statuses = sorted(AccountLifecycleToken.objects.filter(membership=self.invited_membership).values_list("status", flat=True))
        self.assertEqual(statuses, [AccountLifecycleToken.Status.PENDING, AccountLifecycleToken.Status.REVOKED])

    def test_invitation_accept_sets_password_activates_membership_and_verifies_email(self):
        self.client.post(f"/api/v1/users/{self.invited_membership.id}/send-invitation/", {}, format="json", HTTP_HOST=HOST)
        raw_token = re.search(r"accept-invite\?token=([^\s]+)", mail.outbox[0].body).group(1)
        anonymous = APIClient()
        response = anonymous.post(
            "/api/v1/auth/invitations/accept/",
            {"token": raw_token, "password": "AcceptedPass@12345", "full_name": "Accepted User"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 204, response.data)
        self.invited_membership.refresh_from_db()
        self.invited_user.refresh_from_db()
        token = AccountLifecycleToken.objects.get(membership=self.invited_membership)
        self.assertEqual(self.invited_membership.status, TenantUserMembership.Status.ACTIVE)
        self.assertTrue(self.invited_user.check_password("AcceptedPass@12345"))
        self.assertEqual(self.invited_user.full_name, "Accepted User")
        self.assertIsNotNone(self.invited_user.email_verified_at)
        self.assertEqual(token.status, AccountLifecycleToken.Status.USED)
        self.assertTrue(AuditLog.objects.filter(action="auth.invitation_accepted", object_id=self.invited_membership.id).exists())

    def test_invitation_accept_rejects_reuse(self):
        self.client.post(f"/api/v1/users/{self.invited_membership.id}/send-invitation/", {}, format="json", HTTP_HOST=HOST)
        raw_token = re.search(r"accept-invite\?token=([^\s]+)", mail.outbox[0].body).group(1)
        anonymous = APIClient()
        first = anonymous.post(
            "/api/v1/auth/invitations/accept/",
            {"token": raw_token, "password": "AcceptedPass@12345"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(first.status_code, 204, first.data)
        second = anonymous.post(
            "/api/v1/auth/invitations/accept/",
            {"token": raw_token, "password": "AnotherPass@12345"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(second.status_code, 400)

    def test_invitation_send_is_tenant_scoped_by_membership_id(self):
        response = self.client.post(
            f"/api/v1/users/{self.other_membership.id}/send-invitation/",
            {},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(AccountLifecycleToken.objects.count(), 0)

    def test_email_verification_request_and_confirm(self):
        self.assertIsNone(self.admin.email_verified_at)
        request_response = self.client.post(
            "/api/v1/auth/email-verification/request/",
            {},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(request_response.status_code, 204, request_response.data)
        self.assertEqual(len(mail.outbox), 1)
        raw_token = re.search(r"verify-email\?token=([^\s]+)", mail.outbox[0].body).group(1)

        anonymous = APIClient()
        confirm_response = anonymous.post(
            "/api/v1/auth/email-verification/confirm/",
            {"token": raw_token},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(confirm_response.status_code, 204, confirm_response.data)
        self.admin.refresh_from_db()
        token = AccountLifecycleToken.objects.get(purpose=AccountLifecycleToken.Purpose.EMAIL_VERIFICATION)
        self.assertIsNotNone(self.admin.email_verified_at)
        self.assertEqual(token.status, AccountLifecycleToken.Status.USED)
        self.assertTrue(AuditLog.objects.filter(action="auth.email_verified", object_id=self.admin.id).exists())

    def test_email_verification_rejects_expired_token(self):
        self.client.post("/api/v1/auth/email-verification/request/", {}, format="json", HTTP_HOST=HOST)
        raw_token = re.search(r"verify-email\?token=([^\s]+)", mail.outbox[0].body).group(1)
        token = AccountLifecycleToken.objects.get(purpose=AccountLifecycleToken.Purpose.EMAIL_VERIFICATION)
        from django.utils import timezone
        from datetime import timedelta
        token.expires_at = timezone.now() - timedelta(minutes=1)
        token.save(update_fields=["expires_at", "updated_at"])

        response = APIClient().post(
            "/api/v1/auth/email-verification/confirm/",
            {"token": raw_token},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 400)
        token.refresh_from_db()
        self.assertEqual(token.status, AccountLifecycleToken.Status.EXPIRED)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    FRONTEND_BASE_URL="http://localhost:3001",
)
class SessionRevocationHardeningTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "session-admin@example.com", "TENANT_ADMIN")
        cls.admin.set_password("StrongPass@12345")
        cls.admin.save(update_fields=["password"])
        cls.target = create_member(cls.tenant, "session-target@example.com", "CONTENT_EDITOR")
        cls.target.set_password("StrongPass@12345")
        cls.target.save(update_fields=["password"])

    def setUp(self):
        self.client = APIClient()
        mail.outbox = []

    def _login(self, email="session-admin@example.com", password="StrongPass@12345"):
        response = self.client.post(
            "/api/v1/auth/login/",
            {"email": email, "password": password},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(response.status_code, 200, response.data)
        return response.data["access"], response.data["refresh"]

    def test_logout_revokes_existing_access_and_refresh_tokens(self):
        access, refresh = self._login()
        auth_client = APIClient()
        auth_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        logout_response = auth_client.post("/api/v1/auth/logout/", {}, format="json", HTTP_HOST=HOST)
        self.assertEqual(logout_response.status_code, 204, logout_response.data)

        me_response = auth_client.get("/api/v1/auth/me/", HTTP_HOST=HOST)
        self.assertEqual(me_response.status_code, 401)

        refresh_response = self.client.post(
            "/api/v1/auth/refresh/",
            {"refresh": refresh},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(refresh_response.status_code, 401)
        self.assertTrue(AuditLog.objects.filter(action="auth.logout", actor_user=self.admin).exists())

    def test_password_reset_revokes_existing_tokens(self):
        access, refresh = self._login()
        request_response = self.client.post(
            "/api/v1/auth/password-reset/request/",
            {"email": "session-admin@example.com"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(request_response.status_code, 204)
        raw_match = re.search(r"uid=([^&\s]+)&token=([^\s]+)", mail.outbox[0].body)
        self.assertIsNotNone(raw_match, mail.outbox[0].body)
        uid, token = raw_match.groups()
        confirm_response = self.client.post(
            "/api/v1/auth/password-reset/confirm/",
            {"uid": uid, "token": token, "new_password": "NewStrongPass@12345"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(confirm_response.status_code, 204, confirm_response.data)

        auth_client = APIClient()
        auth_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(auth_client.get("/api/v1/auth/me/", HTTP_HOST=HOST).status_code, 401)
        refresh_response = self.client.post(
            "/api/v1/auth/refresh/",
            {"refresh": refresh},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(refresh_response.status_code, 401)

        new_login = self.client.post(
            "/api/v1/auth/login/",
            {"email": "session-admin@example.com", "password": "NewStrongPass@12345"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(new_login.status_code, 200, new_login.data)

    def test_membership_removal_revokes_target_user_existing_token(self):
        target_access, target_refresh = self._login("session-target@example.com")
        admin_access, _ = self._login("session-admin@example.com")
        admin_client = APIClient()
        admin_client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_access}")
        target_membership = TenantUserMembership.objects.get(user=self.target, tenant=self.tenant)

        delete_response = admin_client.delete(f"/api/v1/users/{target_membership.id}/", HTTP_HOST=HOST)
        self.assertEqual(delete_response.status_code, 204, delete_response.data)

        target_client = APIClient()
        target_client.credentials(HTTP_AUTHORIZATION=f"Bearer {target_access}")
        self.assertEqual(target_client.get("/api/v1/auth/me/", HTTP_HOST=HOST).status_code, 401)
        refresh_response = self.client.post(
            "/api/v1/auth/refresh/",
            {"refresh": target_refresh},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(refresh_response.status_code, 401)
        self.assertTrue(AuditLog.objects.filter(action="auth.sessions_revoked", object_id=self.target.id).exists())


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    FRONTEND_BASE_URL="http://localhost:3001",
)
class TwoFactorAndUserLifecycleHardeningTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_platform")
        cls.tenant = Tenant.objects.create(
            name="ABC University",
            slug="abc",
            institution_type=Tenant.InstitutionType.UNIVERSITY,
            status=Tenant.Status.ACTIVE,
        )
        cls.other_tenant = Tenant.objects.create(
            name="XYZ College",
            slug="xyz",
            institution_type=Tenant.InstitutionType.COLLEGE,
            status=Tenant.Status.ACTIVE,
        )
        cls.admin = create_member(cls.tenant, "twofa-admin@example.com", "TENANT_ADMIN")
        cls.admin.set_password("StrongPass@12345")
        cls.admin.save(update_fields=["password"])
        cls.target = create_member(cls.tenant, "twofa-target@example.com", "CONTENT_EDITOR")
        cls.target.set_password("StrongPass@12345")
        cls.target.save(update_fields=["password"])
        cls.other_target = create_member(cls.other_tenant, "twofa-other@example.com", "CONTENT_EDITOR")
        cls.other_target.set_password("StrongPass@12345")
        cls.other_target.save(update_fields=["password"])

    def setUp(self):
        self.client = APIClient()
        mail.outbox = []

    def _login(self, email="twofa-admin@example.com", password="StrongPass@12345", otp_code=None):
        payload = {"email": email, "password": password}
        if otp_code is not None:
            payload["otp_code"] = otp_code
        response = self.client.post("/api/v1/auth/login/", payload, format="json", HTTP_HOST=HOST)
        return response

    def _authenticated_admin_client(self):
        response = self._login()
        self.assertEqual(response.status_code, 200, response.data)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        return client

    def test_two_factor_setup_confirm_requires_login_code_and_audits(self):
        auth_client = self._authenticated_admin_client()
        status_response = auth_client.get("/api/v1/auth/2fa/", HTTP_HOST=HOST)
        self.assertEqual(status_response.status_code, 200, status_response.data)
        self.assertTrue(status_response.data["recommended"])
        self.assertFalse(status_response.data["enabled"])

        setup_response = auth_client.post(
            "/api/v1/auth/2fa/setup/",
            {"current_password": "StrongPass@12345"},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(setup_response.status_code, 200, setup_response.data)
        secret = setup_response.data["manual_key"]
        self.assertIn("otpauth://totp/", setup_response.data["otpauth_uri"])
        device = UserTwoFactorDevice.objects.get(user=self.admin)
        self.assertEqual(device.pending_secret, secret)
        self.assertFalse(device.is_enabled)

        confirm_response = auth_client.post(
            "/api/v1/auth/2fa/confirm/",
            {"code": totp_code(secret)},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(confirm_response.status_code, 204, confirm_response.data)
        device.refresh_from_db()
        self.assertTrue(device.is_enabled)
        self.assertEqual(device.secret, secret)
        self.assertEqual(device.pending_secret, "")

        missing_otp_login = self._login()
        self.assertEqual(missing_otp_login.status_code, 401)
        bad_otp_login = self._login(otp_code="000000")
        self.assertEqual(bad_otp_login.status_code, 401)
        good_otp_login = self._login(otp_code=totp_code(secret))
        self.assertEqual(good_otp_login.status_code, 200, good_otp_login.data)
        self.assertTrue(AuditLog.objects.filter(action="auth.two_factor_enabled", object_id=device.id).exists())
        self.assertTrue(AuditLog.objects.filter(action="auth.two_factor_verified", object_id=device.id).exists())

    def test_two_factor_disable_revokes_existing_tokens(self):
        auth_client = self._authenticated_admin_client()
        setup_response = auth_client.post(
            "/api/v1/auth/2fa/setup/",
            {"current_password": "StrongPass@12345"},
            format="json",
            HTTP_HOST=HOST,
        )
        secret = setup_response.data["manual_key"]
        self.assertEqual(auth_client.post("/api/v1/auth/2fa/confirm/", {"code": totp_code(secret)}, format="json", HTTP_HOST=HOST).status_code, 204)
        login_response = self._login(otp_code=totp_code(secret))
        self.assertEqual(login_response.status_code, 200, login_response.data)
        access = login_response.data["access"]
        session_client = APIClient()
        session_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        disable_response = session_client.post(
            "/api/v1/auth/2fa/disable/",
            {"current_password": "StrongPass@12345", "code": totp_code(secret)},
            format="json",
            HTTP_HOST=HOST,
        )
        self.assertEqual(disable_response.status_code, 204, disable_response.data)
        device = UserTwoFactorDevice.objects.get(user=self.admin)
        self.assertFalse(device.is_enabled)
        self.assertEqual(session_client.get("/api/v1/auth/me/", HTTP_HOST=HOST).status_code, 401)
        self.assertEqual(self._login().status_code, 200)
        self.assertTrue(AuditLog.objects.filter(action="auth.two_factor_disabled", object_id=device.id).exists())

    def test_suspended_membership_can_be_restored_but_old_tokens_stay_revoked(self):
        target_login = self._login("twofa-target@example.com")
        self.assertEqual(target_login.status_code, 200, target_login.data)
        target_access = target_login.data["access"]
        admin_client = self._authenticated_admin_client()
        target_membership = TenantUserMembership.objects.get(user=self.target, tenant=self.tenant)

        suspend_response = admin_client.post(f"/api/v1/users/{target_membership.id}/suspend/", {}, format="json", HTTP_HOST=HOST)
        self.assertEqual(suspend_response.status_code, 200, suspend_response.data)
        target_membership.refresh_from_db()
        self.assertEqual(target_membership.status, TenantUserMembership.Status.SUSPENDED)

        old_client = APIClient()
        old_client.credentials(HTTP_AUTHORIZATION=f"Bearer {target_access}")
        self.assertEqual(old_client.get("/api/v1/auth/me/", HTTP_HOST=HOST).status_code, 401)
        self.assertEqual(self._login("twofa-target@example.com").status_code, 200)

        restore_response = admin_client.post(f"/api/v1/users/{target_membership.id}/restore/", {}, format="json", HTTP_HOST=HOST)
        self.assertEqual(restore_response.status_code, 200, restore_response.data)
        target_membership.refresh_from_db()
        self.assertEqual(target_membership.status, TenantUserMembership.Status.ACTIVE)
        self.assertEqual(old_client.get("/api/v1/auth/me/", HTTP_HOST=HOST).status_code, 401)
        fresh_login = self._login("twofa-target@example.com")
        self.assertEqual(fresh_login.status_code, 200, fresh_login.data)
        self.assertTrue(AuditLog.objects.filter(action="user.membership_suspended", object_id=target_membership.id).exists())
        self.assertTrue(AuditLog.objects.filter(action="user.membership_restored", object_id=target_membership.id).exists())

    def test_suspend_restore_are_tenant_scoped_by_membership_id(self):
        admin_client = self._authenticated_admin_client()
        other_membership = TenantUserMembership.objects.get(user=self.other_target, tenant=self.other_tenant)
        suspend_response = admin_client.post(f"/api/v1/users/{other_membership.id}/suspend/", {}, format="json", HTTP_HOST=HOST)
        restore_response = admin_client.post(f"/api/v1/users/{other_membership.id}/restore/", {}, format="json", HTTP_HOST=HOST)
        self.assertEqual(suspend_response.status_code, 404)
        self.assertEqual(restore_response.status_code, 404)
