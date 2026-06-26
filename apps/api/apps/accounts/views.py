from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.audit.services import record
from apps.rbac.permissions import HasTenantPermission, user_permission_codes
from apps.tenants.middleware import get_current_tenant
from apps.tenants.serializers import TenantSerializer

from .auth_security import bump_session_version
from .models import TenantUserMembership, User, UserTwoFactorDevice
from .serializers import (
    EmailVerificationConfirmSerializer,
    EmailVerificationRequestSerializer,
    HardenedTokenObtainPairSerializer,
    MembershipInvitationAcceptSerializer,
    MembershipInvitationSendSerializer,
    MembershipSerializer,
    MembershipWriteSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    PasswordChangeSerializer,
    SessionVersionTokenRefreshSerializer,
    TwoFactorConfirmSerializer,
    TwoFactorDisableSerializer,
    TwoFactorSetupSerializer,
    UserSerializer,
    is_two_factor_recommended,
)


class HardenedTokenObtainPairView(TokenObtainPairView):
    """JWT login endpoint with failed-attempt lockout and audit logging."""

    serializer_class = HardenedTokenObtainPairSerializer


class SessionVersionTokenRefreshView(TokenRefreshView):
    """Refresh JWT access tokens only when the session version is current."""

    serializer_class = SessionVersionTokenRefreshSerializer


class PasswordResetRequestView(APIView):
    """Request a password-reset email without leaking account existence."""

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordResetConfirmView(APIView):
    """Confirm a password reset token and set the new password."""

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class EmailVerificationRequestView(APIView):
    """Request a one-time email verification link for the signed-in user."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = EmailVerificationRequestSerializer(data={}, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class EmailVerificationConfirmView(APIView):
    """Confirm a one-time email verification token."""

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        serializer = EmailVerificationConfirmSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MembershipInvitationAcceptView(APIView):
    """Accept an invitation and set the first usable password."""

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        serializer = MembershipInvitationAcceptSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """GET /api/v1/auth/me/ - current user, memberships, and effective permissions."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        tenant = get_current_tenant(request)
        memberships = request.user.memberships.select_related("tenant").filter(
            status=TenantUserMembership.Status.ACTIVE
        )
        feature_access = None
        subadmin_scope = None
        if tenant is not None:
            from apps.accounts.subadmin_access import subadmin_runtime_scope_payload
            from apps.modules.hierarchy import hierarchy_feature_access_payload

            feature_access = hierarchy_feature_access_payload(tenant, user=request.user)
            subadmin_scope = subadmin_runtime_scope_payload(request.user, tenant)

        return Response(
            {
                "user": UserSerializer(request.user).data,
                "memberships": [
                    {
                        "tenant": TenantSerializer(m.tenant).data,
                        "membership": MembershipSerializer(m).data,
                    }
                    for m in memberships
                ],
                "current_tenant": TenantSerializer(tenant).data if tenant else None,
                "permissions": sorted(user_permission_codes(request.user, tenant)) if tenant else [],
                "feature_access": feature_access,
                "subadmin_scope": subadmin_scope,
                "security": _security_snapshot(request.user, tenant),
            }
        )


class LogoutView(APIView):
    """POST /api/v1/auth/logout/ - revoke existing JWT sessions server-side."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        before_version = int(getattr(request.user, "session_version", 1) or 1)
        bump_session_version(request.user)
        record(
            "auth.logout",
            tenant=get_current_tenant(request),
            actor=request.user,
            obj=request.user,
            before={"session_version": before_version},
            after={"session_version": request.user.session_version},
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class TwoFactorStatusView(APIView):
    """Return the signed-in user's two-factor status and recommendation."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(_security_snapshot(request.user, get_current_tenant(request))["two_factor"])


class TwoFactorSetupView(APIView):
    """Start or rotate pending TOTP setup for the signed-in user."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = TwoFactorSetupSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        return Response(serializer.save(), status=status.HTTP_200_OK)


class TwoFactorConfirmView(APIView):
    """Confirm a pending TOTP setup code and enable two-factor login."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = TwoFactorConfirmSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class TwoFactorDisableView(APIView):
    """Disable two-factor login after password and TOTP verification."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = TwoFactorDisableSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserListView(generics.ListCreateAPIView):
    """Tenant membership list/create endpoint.

    GET returns memberships of the current tenant only.
    POST creates a user if needed, creates/updates the tenant membership,
    and assigns system or tenant-custom roles by code.
    """

    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "users.view", "POST": "users.invite"}

    def get_serializer_class(self):
        if self.request.method == "POST":
            return MembershipWriteSerializer
        return MembershipSerializer

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return (
            TenantUserMembership.objects.for_tenant(tenant)
            .select_related("user")
            .prefetch_related("membership_roles__role")
            .order_by("user__email")
        )

    def perform_create(self, serializer):
        tenant = get_current_tenant(self.request)
        instance = serializer.save()
        record(
            "user.membership_created",
            tenant=tenant,
            actor=self.request.user,
            obj=instance,
            after=_membership_snapshot(instance),
            request=self.request,
        )


class UserDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Manage a tenant membership by membership ID.

    DELETE is implemented as a safe soft removal: the membership status
    becomes removed, preserving audit-friendly historical records.
    """

    permission_classes = [HasTenantPermission]
    required_permission = {
        "GET": "users.view",
        "PATCH": "users.update",
        "PUT": "users.update",
        "DELETE": "users.suspend",
    }

    def get_serializer_class(self):
        if self.request.method in {"PATCH", "PUT"}:
            return MembershipWriteSerializer
        return MembershipSerializer

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return (
            TenantUserMembership.objects.for_tenant(tenant)
            .select_related("user")
            .prefetch_related("membership_roles__role")
        )

    def perform_update(self, serializer):
        tenant = get_current_tenant(self.request)
        before = _membership_snapshot(serializer.instance)
        instance = serializer.save()
        if instance.status in {TenantUserMembership.Status.SUSPENDED, TenantUserMembership.Status.REMOVED}:
            _revoke_user_sessions(instance.user, tenant=tenant, actor=self.request.user, request=self.request, reason="membership_status_change")
        record(
            "user.membership_updated",
            tenant=tenant,
            actor=self.request.user,
            obj=instance,
            before=before,
            after=_membership_snapshot(instance),
            request=self.request,
        )

    def perform_destroy(self, instance):
        tenant = get_current_tenant(self.request)
        before = _membership_snapshot(instance)
        instance.status = TenantUserMembership.Status.REMOVED
        instance.save(update_fields=["status", "updated_at"])
        _revoke_user_sessions(instance.user, tenant=tenant, actor=self.request.user, request=self.request, reason="membership_removed")
        record(
            "user.membership_removed",
            tenant=tenant,
            actor=self.request.user,
            obj=instance,
            before=before,
            after=_membership_snapshot(instance),
            request=self.request,
        )


class UserInvitationSendView(APIView):
    """Send or resend a one-time invitation for a tenant membership."""

    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "users.invite"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        try:
            membership = (
                TenantUserMembership.objects.for_tenant(tenant)
                .select_related("tenant", "user")
                .get(pk=pk)
            )
        except TenantUserMembership.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)
        serializer = MembershipInvitationSendSerializer(data={}, context={"request": request, "membership": membership})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserSuspendView(APIView):
    """Suspend a tenant membership and immediately revoke the user's sessions."""

    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "users.suspend"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        try:
            membership = TenantUserMembership.objects.for_tenant(tenant).select_related("user").get(pk=pk)
        except TenantUserMembership.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)
        if membership.status == TenantUserMembership.Status.REMOVED:
            return Response({"detail": "Removed memberships cannot be suspended."}, status=status.HTTP_400_BAD_REQUEST)
        before = _membership_snapshot(membership)
        membership.status = TenantUserMembership.Status.SUSPENDED
        membership.save(update_fields=["status", "updated_at"])
        _revoke_user_sessions(membership.user, tenant=tenant, actor=request.user, request=request, reason="membership_suspended")
        record(
            "user.membership_suspended",
            tenant=tenant,
            actor=request.user,
            obj=membership,
            before=before,
            after=_membership_snapshot(membership),
            request=request,
        )
        return Response(MembershipSerializer(membership).data, status=status.HTTP_200_OK)


class UserRestoreView(APIView):
    """Restore a suspended tenant membership without reusing old sessions."""

    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "users.update"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        try:
            membership = TenantUserMembership.objects.for_tenant(tenant).select_related("user").get(pk=pk)
        except TenantUserMembership.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)
        if membership.status == TenantUserMembership.Status.REMOVED:
            return Response({"detail": "Removed memberships must be re-invited instead of restored."}, status=status.HTTP_400_BAD_REQUEST)
        before = _membership_snapshot(membership)
        membership.status = TenantUserMembership.Status.ACTIVE
        membership.save(update_fields=["status", "updated_at"])
        record(
            "user.membership_restored",
            tenant=tenant,
            actor=request.user,
            obj=membership,
            before=before,
            after=_membership_snapshot(membership),
            request=request,
        )
        return Response(MembershipSerializer(membership).data, status=status.HTTP_200_OK)


def _revoke_user_sessions(user: User, *, tenant, actor, request, reason: str):
    before_version = int(getattr(user, "session_version", 1) or 1)
    bump_session_version(user)
    record(
        "auth.sessions_revoked",
        tenant=tenant,
        actor=actor,
        obj=user,
        before={"session_version": before_version},
        after={"session_version": user.session_version, "reason": reason},
        request=request,
    )

def _membership_snapshot(instance):
    return {
        "id": str(instance.id),
        "user_email": instance.user.email,
        "user_full_name": instance.user.full_name,
        "status": instance.status,
        "designation": instance.designation,
        "membership_type": instance.membership_type,
        "user_session_version": instance.user.session_version,
        "roles": sorted(
            instance.membership_roles.select_related("role").values_list("role__code", flat=True)
        ),
    }


def _security_snapshot(user: User, tenant):
    device = getattr(user, "two_factor_device", None)
    return {
        "two_factor": {
            "enabled": bool(device and device.is_enabled),
            "recommended": is_two_factor_recommended(user, tenant),
            "confirmed_at": device.confirmed_at if device else None,
            "last_verified_at": device.last_verified_at if device else None,
        }
    }

from .models import SubAdminAccessProfile
from .serializers import SubAdminAccessProfileSerializer, SubAdminAccessWriteSerializer
from .subadmin_access import subadmin_catalog_payload


class SubAdminAccessCatalogView(APIView):
    """Plain-language sub-admin access templates for Master Admins."""

    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "users.view"}

    def get(self, request):
        return Response(subadmin_catalog_payload(get_current_tenant(request)))


class SubAdminAccessListCreateView(generics.ListCreateAPIView):
    """No-code user creation plus website-area access assignment."""

    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "users.view", "POST": "users.invite"}

    def get_serializer_class(self):
        if self.request.method == "POST":
            return SubAdminAccessWriteSerializer
        return SubAdminAccessProfileSerializer

    def get_queryset(self):
        return (
            SubAdminAccessProfile.objects.for_tenant(get_current_tenant(self.request))
            .select_related("membership__user", "managed_role")
            .prefetch_related("page_assignments", "department_assignments")
            .order_by("membership__user__full_name", "membership__user__email")
        )

    def perform_create(self, serializer):
        tenant = get_current_tenant(self.request)
        profile = serializer.save()
        record(
            "subadmin.access_created",
            tenant=tenant,
            actor=self.request.user,
            obj=profile,
            after=_subadmin_access_snapshot(profile),
            request=self.request,
        )


class SubAdminAccessDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [HasTenantPermission]
    required_permission = {
        "GET": "users.view",
        "PATCH": "users.update",
        "PUT": "users.update",
        "DELETE": "users.suspend",
    }

    def get_serializer_class(self):
        if self.request.method in {"PATCH", "PUT"}:
            return SubAdminAccessWriteSerializer
        return SubAdminAccessProfileSerializer

    def get_queryset(self):
        return (
            SubAdminAccessProfile.objects.for_tenant(get_current_tenant(self.request))
            .select_related("membership__user", "managed_role")
            .prefetch_related("page_assignments", "department_assignments")
        )

    def perform_update(self, serializer):
        tenant = get_current_tenant(self.request)
        before = _subadmin_access_snapshot(serializer.instance)
        profile = serializer.save()
        record(
            "subadmin.access_updated",
            tenant=tenant,
            actor=self.request.user,
            obj=profile,
            before=before,
            after=_subadmin_access_snapshot(profile),
            request=self.request,
        )

    def perform_destroy(self, instance):
        tenant = get_current_tenant(self.request)
        before = _subadmin_access_snapshot(instance)
        membership = instance.membership
        membership.status = TenantUserMembership.Status.REMOVED
        membership.save(update_fields=["status", "updated_at"])
        _revoke_user_sessions(membership.user, tenant=tenant, actor=self.request.user, request=self.request, reason="subadmin_access_removed")
        record(
            "subadmin.access_removed",
            tenant=tenant,
            actor=self.request.user,
            obj=instance,
            before=before,
            after={**before, "membership_status": membership.status, "user_session_version": membership.user.session_version},
            request=self.request,
        )


def _subadmin_access_snapshot(profile):
    return {
        "id": str(profile.id),
        "membership_id": str(profile.membership_id),
        "user_email": profile.membership.user.email,
        "access_template_key": profile.access_template_key,
        "area_keys": list(profile.area_keys or []),
        "page_scope": profile.page_scope,
        "can_review": profile.can_review,
        "can_publish": profile.can_publish,
        "managed_role": profile.managed_role.code if profile.managed_role_id else "",
        "page_ids": [str(page_id) for page_id in profile.page_assignments.values_list("id", flat=True)],
        "department_ids": [str(dept_id) for dept_id in profile.department_assignments.values_list("id", flat=True)],
    }


class PasswordChangeView(APIView):
    """Allow a signed-in user to change their own password."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        # Revoke other active sessions for security by bumping session version
        bump_session_version(user)
        record(
            "auth.password_changed",
            tenant=get_current_tenant(request),
            actor=user,
            obj=user,
            after={"email": user.email},
            request=request,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

