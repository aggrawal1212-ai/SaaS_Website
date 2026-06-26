from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.conf import settings
from django.core.mail import send_mail
from django.core.exceptions import ObjectDoesNotExist
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.utils import timezone
from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken

from apps.audit.services import record
from apps.rbac.models import MembershipRole, Role
from apps.tenants.middleware import get_current_tenant

from .auth_security import (
    bump_session_version,
    clear_login_lockout,
    create_email_verification_token,
    create_membership_invitation,
    email_fingerprint,
    get_pending_lifecycle_token,
    locked_until,
    mark_lifecycle_token_used,
    register_login_failure,
    register_login_success,
    token_session_version_matches,
)
from .models import AccountLifecycleToken, TenantUserMembership, User, UserTwoFactorDevice
from .two_factor import generate_totp_secret, otpauth_uri, verify_totp_code


class HardenedTokenObtainPairSerializer(TokenObtainPairSerializer):
    """JWT login serializer with DB-backed lockout, 2FA and audit hooks."""

    otp_code = serializers.CharField(required=False, allow_blank=True, write_only=True)
    access_code = serializers.CharField(required=False, allow_blank=True, write_only=True)

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["session_version"] = int(getattr(user, "session_version", 1) or 1)
        token["email_verified"] = bool(getattr(user, "is_email_verified", False))
        return token

    default_error_messages = {
        **TokenObtainPairSerializer.default_error_messages,
        "locked": "Too many failed login attempts. Try again later or use password reset.",
    }

    def validate(self, attrs):
        request = self.context.get("request")
        email = attrs.get(self.username_field) or attrs.get("email")
        otp_code = attrs.pop("otp_code", "")
        access_code = attrs.pop("access_code", "")
        if locked_until(email):
            raise AuthenticationFailed(self.error_messages["locked"], code="account_locked")
        try:
            data = super().validate(attrs)
        except AuthenticationFailed:
            state = register_login_failure(email)
            record(
                "auth.login_failed",
                tenant=get_current_tenant(request) if request is not None else None,
                actor=None,
                before=None,
                after={
                    "email_hash": email_fingerprint(email),
                    "failed_attempts": state.failed_attempts if state else 0,
                    "locked_until": state.locked_until.isoformat() if state and state.locked_until else None,
                },
                request=request,
            )
            raise
        self._validate_tenant_access_code(access_code, request)

        device = getattr(self.user, "two_factor_device", None)
        if device and device.is_enabled:
            if not verify_totp_code(device.secret, otp_code):
                record(
                    "auth.two_factor_failed",
                    tenant=get_current_tenant(request) if request is not None else None,
                    actor=self.user,
                    obj=self.user,
                    after={"email": self.user.email},
                    request=request,
                )
                raise AuthenticationFailed("Two-factor verification is required.", code="two_factor_required")
            device.last_verified_at = timezone.now()
            device.save(update_fields=["last_verified_at", "updated_at"])
            record(
                "auth.two_factor_verified",
                tenant=get_current_tenant(request) if request is not None else None,
                actor=self.user,
                obj=device,
                after={"email": self.user.email},
                request=request,
            )
        register_login_success(email)
        record(
            "auth.login_success",
            tenant=get_current_tenant(request) if request is not None else None,
            actor=self.user,
            obj=self.user,
            after={"email": self.user.email, "two_factor_used": bool(device and device.is_enabled)},
            request=request,
        )
        return data


    def _validate_tenant_access_code(self, access_code, request):
        """Require the platform-issued institution access code for tenant users.

        Platform staff/superusers remain able to sign in without an institution
        code. Tenant users with one or more active memberships must provide the
        code when their tenant onboarding profile requires it.
        """
        user = self.user
        if getattr(user, "is_superuser", False) or getattr(user, "is_platform_staff", False):
            return
        memberships = (
            TenantUserMembership.objects
            .filter(user=user, status=TenantUserMembership.Status.ACTIVE)
            .select_related("tenant", "tenant__onboarding_profile")
        )
        required_profiles = []
        for membership in memberships:
            try:
                profile = membership.tenant.onboarding_profile
            except ObjectDoesNotExist:
                profile = None
            if profile and profile.login_access_code_required and profile.login_access_code_hash:
                required_profiles.append(profile)
        if not required_profiles:
            return
        if not (access_code or "").strip():
            record(
                "auth.tenant_access_code_missing",
                tenant=get_current_tenant(request) if request is not None else None,
                actor=user,
                obj=user,
                after={"email": user.email, "tenant_count": len(required_profiles)},
                request=request,
            )
            raise AuthenticationFailed("Institution access code is required for this tenant login.", code="tenant_access_code_required")
        if not any(profile.check_login_access_code(access_code) for profile in required_profiles):
            record(
                "auth.tenant_access_code_failed",
                tenant=get_current_tenant(request) if request is not None else None,
                actor=user,
                obj=user,
                after={"email": user.email, "tenant_count": len(required_profiles)},
                request=request,
            )
            raise AuthenticationFailed("Institution access code is invalid.", code="tenant_access_code_invalid")
        record(
            "auth.tenant_access_code_verified",
            tenant=get_current_tenant(request) if request is not None else None,
            actor=user,
            obj=user,
            after={"email": user.email},
            request=request,
        )


class SessionVersionTokenRefreshSerializer(TokenRefreshSerializer):
    """Reject refresh tokens invalidated by logout, reset, or suspension."""

    def validate(self, attrs):
        refresh = RefreshToken(attrs["refresh"])
        user_id = refresh.get(api_settings.USER_ID_CLAIM)
        user = User.objects.filter(**{api_settings.USER_ID_FIELD: user_id}).first()
        if user is None or not user.is_active:
            raise AuthenticationFailed("This session is no longer valid.", code="session_revoked")
        if not token_session_version_matches(user, refresh.get("session_version")):
            raise AuthenticationFailed("This session has been revoked. Please sign in again.", code="session_revoked")
        return super().validate(attrs)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def save(self, **kwargs):
        request = self.context.get("request")
        email = self.validated_data["email"].strip().lower()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user is None:
            record(
                "auth.password_reset_requested_unknown_email",
                tenant=get_current_tenant(request) if request is not None else None,
                actor=None,
                after={"email_hash": email_fingerprint(email)},
                request=request,
            )
            return {"email_sent": False}

        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        frontend_base_url = str(getattr(settings, "FRONTEND_BASE_URL", "http://localhost:3000")).rstrip("/")
        reset_url = f"{frontend_base_url}/auth/reset-password?uid={uid}&token={token}"
        subject = "Reset your HEI SaaS password"
        body = (
            f"A password reset was requested for {user.email}.\n\n"
            f"Open this link to set a new password:\n{reset_url}\n\n"
            "If you did not request this, ignore this email."
        )
        send_mail(subject, body, getattr(settings, "DEFAULT_FROM_EMAIL", "webmaster@localhost"), [user.email], fail_silently=False)
        record(
            "auth.password_reset_requested",
            tenant=get_current_tenant(request) if request is not None else None,
            actor=None,
            obj=user,
            after={"email": user.email},
            request=request,
        )
        return {"email_sent": True}


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate(self, attrs):
        try:
            user_id = force_str(urlsafe_base64_decode(attrs["uid"]))
            user = User.objects.get(pk=user_id, is_active=True)
        except Exception:
            raise serializers.ValidationError({"token": "Password reset link is invalid or expired."})
        if not default_token_generator.check_token(user, attrs["token"]):
            raise serializers.ValidationError({"token": "Password reset link is invalid or expired."})
        validate_password(attrs["new_password"], user)
        attrs["user"] = user
        return attrs

    def save(self, **kwargs):
        request = self.context.get("request")
        user = self.validated_data["user"]
        user.set_password(self.validated_data["new_password"])
        user.save(update_fields=["password", "updated_at"])
        bump_session_version(user)
        clear_login_lockout(user.email)
        record(
            "auth.password_reset_confirmed",
            tenant=get_current_tenant(request) if request is not None else None,
            actor=None,
            obj=user,
            after={"email": user.email},
            request=request,
        )
        return user


class EmailVerificationRequestSerializer(serializers.Serializer):
    def save(self, **kwargs):
        request = self.context.get("request")
        user = request.user
        tenant = get_current_tenant(request) if request is not None else None
        token_obj, raw_token = create_email_verification_token(user=user, tenant=tenant, actor=user)
        frontend_base_url = str(getattr(settings, "FRONTEND_BASE_URL", "http://localhost:3000")).rstrip("/")
        verify_url = f"{frontend_base_url}/auth/verify-email?token={raw_token}"
        send_mail(
            "Verify your HEI SaaS email",
            (
                f"An email verification was requested for {user.email}.\n\n"
                f"Open this link to verify the address:\n{verify_url}\n\n"
                "If you did not request this, ignore this email."
            ),
            getattr(settings, "DEFAULT_FROM_EMAIL", "webmaster@localhost"),
            [user.email],
            fail_silently=False,
        )
        record(
            "auth.email_verification_requested",
            tenant=tenant,
            actor=user,
            obj=token_obj,
            after={"email": user.email, "expires_at": token_obj.expires_at.isoformat()},
            request=request,
        )
        return {"email_sent": True}


class EmailVerificationConfirmSerializer(serializers.Serializer):
    token = serializers.CharField()

    def validate_token(self, value):
        token = get_pending_lifecycle_token(value, purpose=AccountLifecycleToken.Purpose.EMAIL_VERIFICATION)
        if token is None:
            raise serializers.ValidationError("Verification link is invalid or expired.")
        return token

    def save(self, **kwargs):
        request = self.context.get("request")
        token = self.validated_data["token"]
        user = token.user
        user.email_verified_at = timezone.now()
        user.save(update_fields=["email_verified_at", "updated_at"])
        mark_lifecycle_token_used(token)
        record(
            "auth.email_verified",
            tenant=token.tenant,
            actor=getattr(request, "user", None) if request is not None else None,
            obj=user,
            after={"email": user.email},
            request=request,
        )
        return user


class MembershipInvitationSendSerializer(serializers.Serializer):
    def save(self, **kwargs):
        request = self.context["request"]
        membership = self.context["membership"]
        if membership.status == TenantUserMembership.Status.REMOVED:
            raise serializers.ValidationError("Removed memberships cannot be invited.")
        if membership.status == TenantUserMembership.Status.SUSPENDED:
            raise serializers.ValidationError("Suspended memberships cannot be invited until restored.")
        if membership.status != TenantUserMembership.Status.INVITED:
            membership.status = TenantUserMembership.Status.INVITED
            membership.save(update_fields=["status", "updated_at"])
        token_obj, raw_token = create_membership_invitation(membership=membership, actor=request.user)
        frontend_base_url = str(getattr(settings, "FRONTEND_BASE_URL", "http://localhost:3000")).rstrip("/")
        invite_url = f"{frontend_base_url}/auth/accept-invite?token={raw_token}"
        send_mail(
            f"Invitation to manage {membership.tenant.name}",
            (
                f"You have been invited to manage {membership.tenant.name} on HEI SaaS.\n\n"
                f"Open this link to accept the invitation and set your password:\n{invite_url}\n\n"
                "If you did not expect this invitation, ignore this email."
            ),
            getattr(settings, "DEFAULT_FROM_EMAIL", "webmaster@localhost"),
            [membership.user.email],
            fail_silently=False,
        )
        record(
            "auth.invitation_sent",
            tenant=membership.tenant,
            actor=request.user,
            obj=membership,
            after={"email": membership.user.email, "expires_at": token_obj.expires_at.isoformat()},
            request=request,
        )
        return {"email_sent": True}


class MembershipInvitationAcceptSerializer(serializers.Serializer):
    token = serializers.CharField()
    full_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, min_length=8)

    def validate_token(self, value):
        token = get_pending_lifecycle_token(value, purpose=AccountLifecycleToken.Purpose.MEMBERSHIP_INVITE)
        if token is None or token.membership_id is None:
            raise serializers.ValidationError("Invitation link is invalid or expired.")
        if token.membership.status in {TenantUserMembership.Status.REMOVED, TenantUserMembership.Status.SUSPENDED}:
            raise serializers.ValidationError("Invitation is no longer active.")
        return token

    def validate(self, attrs):
        token = attrs.get("token")
        user = token.user if token is not None else None
        validate_password(attrs["password"], user)
        return attrs

    @transaction.atomic
    def save(self, **kwargs):
        request = self.context.get("request")
        token = self.validated_data["token"]
        membership = token.membership
        user = token.user
        full_name = self.validated_data.get("full_name")
        phone = self.validated_data.get("phone")
        if full_name:
            user.full_name = full_name
        if phone is not None:
            user.phone = phone
        user.set_password(self.validated_data["password"])
        user.email_verified_at = timezone.now()
        user.is_active = True
        user.save(update_fields=["full_name", "phone", "password", "email_verified_at", "is_active", "updated_at"])
        bump_session_version(user)
        membership.status = TenantUserMembership.Status.ACTIVE
        membership.save(update_fields=["status", "updated_at"])
        mark_lifecycle_token_used(token)
        clear_login_lockout(user.email)
        record(
            "auth.invitation_accepted",
            tenant=membership.tenant,
            actor=user,
            obj=membership,
            after={"email": user.email, "membership_status": membership.status},
            request=request,
        )
        return membership


class UserSerializer(serializers.ModelSerializer):
    two_factor_enabled = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "email", "full_name", "phone", "is_platform_staff",
            "is_email_verified", "email_verified_at", "two_factor_enabled",
        ]
        read_only_fields = fields

    def get_two_factor_enabled(self, obj):
        device = getattr(obj, "two_factor_device", None)
        return bool(device and device.is_enabled)


def is_two_factor_recommended(user, tenant=None) -> bool:
    if getattr(user, "is_superuser", False) or getattr(user, "is_platform_staff", False):
        return True
    if tenant is None:
        return False
    return TenantUserMembership.objects.filter(
        tenant=tenant,
        user=user,
        status=TenantUserMembership.Status.ACTIVE,
        membership_roles__role__code__in=["TENANT_ADMIN", "MASTER_SUPER_ADMIN", "MASTER_SUPPORT_ADMIN"],
    ).exists()


class TwoFactorStatusSerializer(serializers.Serializer):
    enabled = serializers.BooleanField()
    recommended = serializers.BooleanField()
    confirmed_at = serializers.DateTimeField(allow_null=True)
    last_verified_at = serializers.DateTimeField(allow_null=True)


class TwoFactorSetupSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)

    def validate_current_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def save(self, **kwargs):
        request = self.context["request"]
        secret = generate_totp_secret()
        device, _ = UserTwoFactorDevice.objects.get_or_create(user=request.user)
        device.pending_secret = secret
        device.save(update_fields=["pending_secret", "updated_at"])
        record(
            "auth.two_factor_setup_started",
            tenant=get_current_tenant(request),
            actor=request.user,
            obj=device,
            after={"enabled": device.is_enabled},
            request=request,
        )
        return {
            "manual_key": secret,
            "otpauth_uri": otpauth_uri(secret=secret, user_email=request.user.email),
        }


class TwoFactorConfirmSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=12)

    def validate(self, attrs):
        user = self.context["request"].user
        device = getattr(user, "two_factor_device", None)
        if not device or not device.pending_secret:
            raise serializers.ValidationError({"code": "Start two-factor setup before confirming."})
        if not verify_totp_code(device.pending_secret, attrs["code"]):
            raise serializers.ValidationError({"code": "Two-factor code is invalid."})
        attrs["device"] = device
        return attrs

    def save(self, **kwargs):
        request = self.context["request"]
        device = self.validated_data["device"]
        now = timezone.now()
        device.secret = device.pending_secret
        device.pending_secret = ""
        device.is_enabled = True
        device.confirmed_at = now
        device.disabled_at = None
        device.last_verified_at = now
        device.save(update_fields=["secret", "pending_secret", "is_enabled", "confirmed_at", "disabled_at", "last_verified_at", "updated_at"])
        bump_session_version(request.user)
        record(
            "auth.two_factor_enabled",
            tenant=get_current_tenant(request),
            actor=request.user,
            obj=device,
            after={"enabled": True},
            request=request,
        )
        return device


class TwoFactorDisableSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    code = serializers.CharField(max_length=12)

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.check_password(attrs["current_password"]):
            raise serializers.ValidationError({"current_password": "Current password is incorrect."})
        device = getattr(user, "two_factor_device", None)
        if not device or not device.is_enabled:
            raise serializers.ValidationError({"code": "Two-factor authentication is not enabled."})
        if not verify_totp_code(device.secret, attrs["code"]):
            raise serializers.ValidationError({"code": "Two-factor code is invalid."})
        attrs["device"] = device
        return attrs

    def save(self, **kwargs):
        request = self.context["request"]
        device = self.validated_data["device"]
        device.secret = ""
        device.pending_secret = ""
        device.is_enabled = False
        device.disabled_at = timezone.now()
        device.save(update_fields=["secret", "pending_secret", "is_enabled", "disabled_at", "updated_at"])
        bump_session_version(request.user)
        record(
            "auth.two_factor_disabled",
            tenant=get_current_tenant(request),
            actor=request.user,
            obj=device,
            after={"enabled": False},
            request=request,
        )
        return device


class MembershipSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    roles = serializers.SerializerMethodField()

    class Meta:
        model = TenantUserMembership
        fields = ["id", "user", "status", "designation", "membership_type", "roles"]

    def get_roles(self, obj):
        return [mr.role.code for mr in obj.membership_roles.select_related("role")]


class MembershipWriteSerializer(serializers.Serializer):
    """Create/update a tenant membership and its role assignments.

    The frontend manages tenant users by membership ID, not by raw user ID,
    because one person may belong to multiple HEIs.
    """

    email = serializers.EmailField(required=False)
    full_name = serializers.CharField(max_length=255, required=False)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    password = serializers.CharField(required=False, allow_blank=True, write_only=True, min_length=8)
    status = serializers.ChoiceField(
        choices=TenantUserMembership.Status.choices,
        required=False,
        default=TenantUserMembership.Status.ACTIVE,
    )
    designation = serializers.CharField(max_length=100, required=False, allow_blank=True)
    membership_type = serializers.ChoiceField(
        choices=TenantUserMembership.MembershipType.choices,
        required=False,
        default=TenantUserMembership.MembershipType.STAFF,
    )
    role_codes = serializers.ListField(
        child=serializers.CharField(max_length=64),
        required=False,
        allow_empty=True,
    )

    def validate(self, attrs):
        if self.instance is None:
            if not attrs.get("email"):
                raise serializers.ValidationError({"email": "Email is required."})
            if not attrs.get("full_name"):
                raise serializers.ValidationError({"full_name": "Full name is required."})
        password = attrs.get("password")
        if password:
            validate_password(password)
        return attrs

    def validate_role_codes(self, role_codes):
        tenant = get_current_tenant(self.context["request"])
        if tenant is None:
            raise serializers.ValidationError("No tenant resolved for this request.")
        if not role_codes:
            return []

        roles = Role.objects.filter(code__in=role_codes).filter(
            models_Q_system_or_tenant(tenant)
        )
        found = set(roles.values_list("code", flat=True))
        missing = sorted(set(role_codes) - found)
        if missing:
            raise serializers.ValidationError(f"Unknown or unavailable roles: {', '.join(missing)}")
        return list(dict.fromkeys(role_codes))

    @transaction.atomic
    def create(self, validated_data):
        request = self.context["request"]
        tenant = get_current_tenant(request)
        role_codes = validated_data.pop("role_codes", [])
        password = validated_data.pop("password", "")
        email = validated_data.pop("email").lower()
        full_name = validated_data.pop("full_name")
        phone = validated_data.pop("phone", "")

        user, created = User.objects.get_or_create(
            email=email,
            defaults={"full_name": full_name, "phone": phone, "is_active": True},
        )
        if created:
            if password:
                user.set_password(password)
            else:
                user.set_unusable_password()
            user.save()
        else:
            changed_fields = []
            if user.full_name != full_name:
                user.full_name = full_name
                changed_fields.append("full_name")
            if phone is not None and user.phone != phone:
                user.phone = phone
                changed_fields.append("phone")
            if password:
                user.set_password(password)
                changed_fields.append("password")
            if not user.is_active:
                user.is_active = True
                changed_fields.append("is_active")
            if changed_fields:
                changed_fields.append("updated_at")
                user.save(update_fields=changed_fields)

        membership, _ = TenantUserMembership.objects.update_or_create(
            tenant=tenant,
            user=user,
            defaults={
                "status": validated_data.get("status", TenantUserMembership.Status.ACTIVE),
                "designation": validated_data.get("designation", ""),
                "membership_type": validated_data.get(
                    "membership_type", TenantUserMembership.MembershipType.STAFF
                ),
            },
        )
        self._sync_roles(membership, tenant, role_codes)
        return membership

    @transaction.atomic
    def update(self, instance, validated_data):
        tenant = get_current_tenant(self.context["request"])
        role_codes = validated_data.pop("role_codes", None)
        password = validated_data.pop("password", "")
        email = validated_data.pop("email", None)
        full_name = validated_data.pop("full_name", None)
        phone = validated_data.pop("phone", None)

        user = instance.user
        user_fields = []
        if email is not None and email.lower() != user.email:
            user.email = email.lower()
            user_fields.append("email")
        if full_name is not None and full_name != user.full_name:
            user.full_name = full_name
            user_fields.append("full_name")
        if phone is not None and phone != user.phone:
            user.phone = phone
            user_fields.append("phone")
        if password:
            user.set_password(password)
            user_fields.append("password")
        if user_fields:
            user_fields.append("updated_at")
            user.save(update_fields=user_fields)

        for field in ["status", "designation", "membership_type"]:
            if field in validated_data:
                setattr(instance, field, validated_data[field])
        instance.save()

        if role_codes is not None:
            self._sync_roles(instance, tenant, role_codes)
        return instance

    def _sync_roles(self, membership, tenant, role_codes):
        MembershipRole.objects.filter(membership=membership).delete()
        if not role_codes:
            return
        roles = Role.objects.filter(code__in=role_codes).filter(models_Q_system_or_tenant(tenant))
        MembershipRole.objects.bulk_create(
            [MembershipRole(membership=membership, role=role) for role in roles],
            ignore_conflicts=True,
        )

    def to_representation(self, instance):
        return MembershipSerializer(instance).data


def models_Q_system_or_tenant(tenant):
    from django.db.models import Q

    return Q(tenant__isnull=True) | Q(tenant=tenant)

from django.core.exceptions import ValidationError as DjangoValidationError

from apps.academics.models import Department
from apps.public_site.models import PublicPage
from .models import SubAdminAccessProfile
from .subadmin_access import access_profile_summary, filter_assignable_pages_for_tenant, normalize_access_payload, sync_subadmin_access_profile


class SubAdminAccessProfileSerializer(serializers.ModelSerializer):
    membership = MembershipSerializer(read_only=True)
    assigned_pages = serializers.SerializerMethodField()
    assigned_departments = serializers.SerializerMethodField()
    summary = serializers.SerializerMethodField()

    class Meta:
        model = SubAdminAccessProfile
        fields = [
            "id", "membership", "access_template_key", "area_keys", "page_scope",
            "can_review", "can_publish", "notes", "assigned_pages", "assigned_departments",
            "summary", "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_assigned_pages(self, obj):
        return [
            {"id": str(page.id), "title": page.title, "slug": page.slug, "status": page.status, "page_type_key": page.page_type_key}
            for page in obj.page_assignments.order_by("title", "slug")
        ]

    def get_assigned_departments(self, obj):
        return [
            {"id": str(dept.id), "name": dept.name, "slug": dept.slug, "code": dept.code}
            for dept in obj.department_assignments.order_by("name")
        ]

    def get_summary(self, obj):
        return access_profile_summary(obj)


class SubAdminAccessWriteSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    full_name = serializers.CharField(max_length=255, required=False)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    password = serializers.CharField(required=False, allow_blank=True, write_only=True, min_length=8)
    status = serializers.ChoiceField(choices=TenantUserMembership.Status.choices, required=False, default=TenantUserMembership.Status.ACTIVE)
    designation = serializers.CharField(max_length=100, required=False, allow_blank=True)
    membership_type = serializers.ChoiceField(choices=TenantUserMembership.MembershipType.choices, required=False, default=TenantUserMembership.MembershipType.STAFF)
    access_template_key = serializers.CharField(max_length=64, required=False, allow_blank=True)
    area_keys = serializers.ListField(child=serializers.CharField(max_length=64), required=False, allow_empty=True)
    page_scope = serializers.CharField(max_length=32, required=False, allow_blank=True)
    page_ids = serializers.ListField(child=serializers.UUIDField(), required=False, allow_empty=True)
    department_ids = serializers.ListField(child=serializers.UUIDField(), required=False, allow_empty=True)
    can_review = serializers.BooleanField(required=False)
    can_publish = serializers.BooleanField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        if self.instance is None:
            if not attrs.get("email"):
                raise serializers.ValidationError({"email": "Email is required."})
            if not attrs.get("full_name"):
                raise serializers.ValidationError({"full_name": "Full name is required."})
        access_source = dict(attrs)
        if self.instance is not None:
            access_source = {
                "access_template_key": self.instance.access_template_key,
                "area_keys": list(self.instance.area_keys or []),
                "page_scope": self.instance.page_scope,
                "can_review": self.instance.can_review,
                "can_publish": self.instance.can_publish,
                "notes": self.instance.notes,
                **access_source,
            }
        try:
            attrs["_normalized_access"] = normalize_access_payload(access_source, tenant=self._tenant())
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages)
        return attrs

    def _tenant(self):
        return get_current_tenant(self.context["request"])

    def _page_queryset(self):
        return filter_assignable_pages_for_tenant(self._tenant(), PublicPage.objects.for_tenant(self._tenant()))

    def _department_queryset(self):
        return Department.objects.for_tenant(self._tenant())

    def _resolve_pages(self, page_ids):
        if not page_ids:
            return []
        pages = list(self._page_queryset().filter(id__in=page_ids))
        if len(pages) != len(set(page_ids)):
            raise serializers.ValidationError({"page_ids": "One or more selected pages do not belong to this institution."})
        return pages

    def _resolve_departments(self, department_ids):
        if not department_ids:
            return []
        departments = list(self._department_queryset().filter(id__in=department_ids))
        if len(departments) != len(set(department_ids)):
            raise serializers.ValidationError({"department_ids": "One or more selected departments do not belong to this institution."})
        return departments

    @transaction.atomic
    def create(self, validated_data):
        tenant = self._tenant()
        normalized = validated_data.pop("_normalized_access")
        page_ids = validated_data.pop("page_ids", [])
        department_ids = validated_data.pop("department_ids", [])
        pages = self._resolve_pages(page_ids)
        departments = self._resolve_departments(department_ids)

        membership_payload = {
            "email": validated_data.get("email"),
            "full_name": validated_data.get("full_name"),
            "phone": validated_data.get("phone", ""),
            "password": validated_data.get("password", ""),
            "status": validated_data.get("status", TenantUserMembership.Status.ACTIVE),
            "designation": validated_data.get("designation", ""),
            "membership_type": validated_data.get("membership_type", TenantUserMembership.MembershipType.STAFF),
            "role_codes": [],
        }
        membership_serializer = MembershipWriteSerializer(data=membership_payload, context=self.context)
        membership_serializer.is_valid(raise_exception=True)
        membership = membership_serializer.save()

        profile, _ = SubAdminAccessProfile.objects.update_or_create(
            tenant=tenant,
            membership=membership,
            defaults={**normalized, "updated_by": self.context["request"].user},
        )
        if profile.created_by_id is None:
            profile.created_by = self.context["request"].user
            profile.save(update_fields=["created_by", "updated_at"])
        profile.page_assignments.set(pages)
        profile.department_assignments.set(departments)
        sync_subadmin_access_profile(profile, actor=self.context["request"].user)
        return profile

    @transaction.atomic
    def update(self, instance, validated_data):
        normalized = validated_data.pop("_normalized_access", None) or normalize_access_payload(validated_data, tenant=self._tenant())
        page_ids = validated_data.pop("page_ids", None)
        department_ids = validated_data.pop("department_ids", None)

        membership_updates = {}
        for field in ["email", "full_name", "phone", "password", "status", "designation", "membership_type"]:
            if field in validated_data:
                membership_updates[field] = validated_data[field]
        if membership_updates:
            membership_serializer = MembershipWriteSerializer(
                instance=instance.membership,
                data=membership_updates,
                partial=True,
                context=self.context,
            )
            membership_serializer.is_valid(raise_exception=True)
            membership_serializer.save()

        for key, value in normalized.items():
            setattr(instance, key, value)
        instance.updated_by = self.context["request"].user
        instance.save()
        if page_ids is not None:
            instance.page_assignments.set(self._resolve_pages(page_ids))
        if department_ids is not None:
            instance.department_assignments.set(self._resolve_departments(department_ids))
        sync_subadmin_access_profile(instance, actor=self.context["request"].user)
        return instance

    def to_representation(self, instance):
        return SubAdminAccessProfileSerializer(instance, context=self.context).data


class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_old_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Old password is incorrect.")
        return value

    def validate_new_password(self, value):
        validate_password(value, self.context["request"].user)
        return value

    def save(self, **kwargs):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.save()
        return user

