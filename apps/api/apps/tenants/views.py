from django.http import Http404, HttpResponse
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated

from apps.audit.services import audit_snapshot, record
from apps.rbac.permissions import HasTenantPermission, IsPlatformStaff

from .domain_management import create_custom_domain, ensure_subdomain_fallback, set_primary_domain, verify_domain
from .middleware import get_current_tenant
from .models import Tenant, TenantActivationRequest, TenantDomain, TenantSettings, TenantTheme
from .serializers import (
    TenantDomainCreateSerializer,
    TenantDomainSerializer,
    TenantDomainUpdateSerializer,
    TenantDomainVerificationSerializer,
    TenantActivationRequestActionSerializer,
    TenantActivationRequestCreateSerializer,
    TenantActivationRequestStatusLookupSerializer,
    TenantOnboardingActionSerializer,
    TenantOnboardingSerializer,
    PlatformTenantFeatureAccessUpdateSerializer,
    TenantStarterSetupSerializer,
    TenantSerializer,
    TenantSettingsSerializer,
    TenantThemeSerializer,
)


class TenantCurrentView(generics.RetrieveAPIView):
    """GET /api/v1/tenants/current/ - the tenant resolved for this request."""

    serializer_class = TenantSerializer
    permission_classes = [HasTenantPermission]

    def get_object(self):
        tenant = get_current_tenant(self.request)
        if tenant is None:
            raise Http404
        return tenant


class TenantListView(generics.ListAPIView):
    """GET /api/v1/tenants/ - platform staff only."""

    serializer_class = TenantSerializer
    permission_classes = [IsAuthenticated, IsPlatformStaff]
    queryset = Tenant.objects.all().order_by("name")


class TenantSettingsView(generics.RetrieveUpdateAPIView):
    serializer_class = TenantSettingsSerializer
    permission_classes = [HasTenantPermission]
    required_permission = {
        "GET": "tenant.view_settings",
        "PUT": "tenant.update_settings",
        "PATCH": "tenant.update_settings",
    }

    def get_object(self):
        tenant = get_current_tenant(self.request)
        obj, _ = TenantSettings.objects.get_or_create(tenant=tenant)
        return obj

    def perform_update(self, serializer):
        instance = serializer.save()
        record("tenant.settings_updated", tenant=instance.tenant,
               actor=self.request.user, obj=instance, request=self.request)


class TenantThemeView(generics.RetrieveUpdateAPIView):
    serializer_class = TenantThemeSerializer
    permission_classes = [HasTenantPermission]
    required_permission = {
        "GET": "tenant.view_settings",
        "PUT": "tenant.update_theme",
        "PATCH": "tenant.update_theme",
    }

    def get_object(self):
        tenant = get_current_tenant(self.request)
        obj, _ = TenantTheme.objects.get_or_create(tenant=tenant)
        return obj

    def perform_update(self, serializer):
        instance = serializer.save()
        record("tenant.theme_updated", tenant=instance.tenant,
               actor=self.request.user, obj=instance, request=self.request)


class TenantDomainListCreateView(generics.ListCreateAPIView):
    permission_classes = [HasTenantPermission]
    required_permission = {
        "GET": "tenant.view_settings",
        "POST": "tenant.manage_domains",
    }

    def get_serializer_class(self):
        if self.request.method == "POST":
            return TenantDomainCreateSerializer
        return TenantDomainSerializer

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        ensure_subdomain_fallback(tenant)
        return TenantDomain.objects.filter(tenant=tenant).order_by("-is_primary", "domain_type", "domain")

    def create(self, request, *args, **kwargs):
        tenant = get_current_tenant(request)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            domain = create_custom_domain(
                tenant,
                serializer.validated_data["domain"],
                make_primary=serializer.validated_data.get("make_primary", False),
                redirect_mode=serializer.validated_data.get("redirect_mode") or TenantDomain.RedirectMode.NONE,
            )
        except ValueError as exc:
            return Response({"domain": [str(exc)]}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as exc:
            # Unique domain collisions arrive here on some DB backends.
            if "unique" in str(exc).lower() or "duplicate" in str(exc).lower():
                return Response({"domain": ["This domain is already connected to another institution."]}, status=status.HTTP_400_BAD_REQUEST)
            raise
        record(
            "tenant.domain_requested",
            tenant=tenant,
            actor=request.user,
            obj=domain,
            after=audit_snapshot(domain),
            request=request,
        )
        return Response(TenantDomainSerializer(domain, context={"request": request}).data, status=status.HTTP_201_CREATED)


class TenantDomainDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TenantDomainSerializer
    permission_classes = [HasTenantPermission]
    required_permission = {
        "GET": "tenant.view_settings",
        "PATCH": "tenant.manage_domains",
        "PUT": "tenant.manage_domains",
        "DELETE": "tenant.manage_domains",
    }

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        ensure_subdomain_fallback(tenant)
        return TenantDomain.objects.filter(tenant=tenant)

    def get_serializer_class(self):
        if self.request.method in {"PUT", "PATCH"}:
            return TenantDomainUpdateSerializer
        return TenantDomainSerializer

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        before = audit_snapshot(instance)
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        requested_is_primary = serializer.validated_data.pop("is_primary", None)
        make_primary = serializer.validated_data.pop("make_primary", False) or requested_is_primary is True
        serializer.save()
        instance.refresh_from_db()
        if make_primary:
            try:
                set_primary_domain(instance)
            except ValueError as exc:
                return Response({"is_primary": [str(exc)]}, status=status.HTTP_400_BAD_REQUEST)
        record(
            "tenant.domain_updated",
            tenant=instance.tenant,
            actor=request.user,
            obj=instance,
            before=before,
            after=audit_snapshot(instance),
            request=request,
        )
        return Response(TenantDomainSerializer(instance, context={"request": request}).data)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.domain_type == TenantDomain.DomainType.SUBDOMAIN:
            return Response({"domain": ["The automatic platform subdomain fallback cannot be deleted."]}, status=status.HTTP_400_BAD_REQUEST)
        before = audit_snapshot(instance)
        tenant = instance.tenant
        self.perform_destroy(instance)
        ensure_subdomain_fallback(tenant)
        record("tenant.domain_deleted", tenant=tenant, actor=request.user, before=before, request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class TenantDomainVerifyView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = "tenant.manage_domains"

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        ensure_subdomain_fallback(tenant)
        try:
            domain = TenantDomain.objects.get(tenant=tenant, pk=pk)
        except TenantDomain.DoesNotExist:
            raise Http404
        serializer = TenantDomainVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data.get("force") and not request.user.is_superuser and not getattr(request.user, "is_platform_staff", False):
            return Response({"force": ["Only platform staff can force domain verification."]}, status=status.HTTP_403_FORBIDDEN)
        before = audit_snapshot(domain)
        domain, verification_result = verify_domain(
            domain,
            observed_txt_values=serializer.validated_data.get("observed_txt_values"),
            observed_cname_target=serializer.validated_data.get("observed_cname_target", ""),
            force=serializer.validated_data.get("force", False),
        )
        record(
            "tenant.domain_verified" if domain.verification_status == TenantDomain.VerificationStatus.VERIFIED else "tenant.domain_verification_failed",
            tenant=tenant,
            actor=request.user,
            obj=domain,
            before=before,
            after={"domain": audit_snapshot(domain), "verification_result": verification_result},
            request=request,
        )
        return Response({
            "domain": TenantDomainSerializer(domain, context={"request": request}).data,
            "verification_result": verification_result,
        })


class TenantOnboardingView(APIView):
    """Platform staff creates an institution tenant and its master admin login."""

    permission_classes = [IsAuthenticated, IsPlatformStaff]

    def post(self, request):
        serializer = TenantOnboardingSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        result = serializer.save()
        ensure_subdomain_fallback(result["tenant"])
        record(
            "tenant.onboarded",
            tenant=result["tenant"],
            actor=request.user,
            obj=result["tenant"],
            after={"master_admin": result["admin_user"].email, "preset_key": result["preset_key"]},
            request=request,
        )
        return Response(serializer.to_representation(result), status=status.HTTP_201_CREATED)



class PlatformTenantOnboardingOverviewView(APIView):
    """Platform staff overview of all institution onboarding/handoff states."""

    permission_classes = [IsAuthenticated, IsPlatformStaff]

    def get(self, request):
        from .onboarding import platform_onboarding_overview

        limit = int(request.query_params.get("limit") or 100)
        return Response(platform_onboarding_overview(limit=limit))


class PlatformTenantOnboardingDetailView(APIView):
    """Read one institution onboarding handoff package."""

    permission_classes = [IsAuthenticated, IsPlatformStaff]

    def get(self, request, tenant_slug):
        from .onboarding import build_tenant_onboarding_handoff

        tenant = generics.get_object_or_404(Tenant, slug=tenant_slug)
        return Response(build_tenant_onboarding_handoff(tenant))


class PlatformTenantFeatureAccessUpdateView(APIView):
    """Platform superuser/support edits institution subtype, feature access and access-code policy."""

    permission_classes = [IsAuthenticated, IsPlatformStaff]

    def patch(self, request, tenant_slug):
        from .onboarding import update_platform_tenant_feature_access

        tenant = generics.get_object_or_404(Tenant, slug=tenant_slug)
        serializer = PlatformTenantFeatureAccessUpdateSerializer(data=request.data, context={"tenant": tenant, "request": request})
        serializer.is_valid(raise_exception=True)
        try:
            payload = update_platform_tenant_feature_access(tenant, serializer.validated_data, actor=request.user)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(payload)


class PlatformTenantStarterSetupView(APIView):
    """Apply or preview starter setup for an institution from the platform side."""

    permission_classes = [IsAuthenticated, IsPlatformStaff]

    def post(self, request, tenant_slug):
        from .onboarding import apply_starter_setup_for_tenant

        tenant = generics.get_object_or_404(Tenant, slug=tenant_slug)
        serializer = TenantStarterSetupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            payload = apply_starter_setup_for_tenant(
                tenant,
                serializer.validated_data,
                actor=request.user,
                dry_run=serializer.validated_data.get("dry_run", False),
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(payload)


class PlatformTenantOnboardingActionView(APIView):
    """Advance/reopen/block an institution onboarding workflow."""

    permission_classes = [IsAuthenticated, IsPlatformStaff]

    def post(self, request, tenant_slug):
        from .onboarding import update_onboarding_lifecycle

        tenant = generics.get_object_or_404(Tenant, slug=tenant_slug)
        serializer = TenantOnboardingActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            payload = update_onboarding_lifecycle(
                tenant,
                action=serializer.validated_data["action"],
                actor=request.user,
                notes=serializer.validated_data.get("notes", ""),
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(payload)



class TenantWelcomeView(APIView):
    """First-login welcome/checklist package for tenant administrators."""

    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view"}

    def get(self, request):
        from .onboarding import build_tenant_welcome_package

        return Response(build_tenant_welcome_package(get_current_tenant(request)))


class TenantWelcomeSnapshotView(APIView):
    """Explicitly persist the current welcome checklist snapshot."""

    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "website.view"}

    def post(self, request):
        from .onboarding import save_tenant_welcome_snapshot

        return Response(save_tenant_welcome_snapshot(get_current_tenant(request), actor=request.user, request=request))


class TenantHandoffExportView(APIView):
    """Export tenant handoff summary for local sharing/training."""

    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view"}

    def get(self, request):
        from .onboarding import build_tenant_onboarding_handoff, render_handoff_summary_markdown

        tenant = get_current_tenant(request)
        export_format = (request.query_params.get("format") or "markdown").lower()
        if export_format == "json":
            return Response(build_tenant_onboarding_handoff(tenant))
        content = render_handoff_summary_markdown(tenant)
        response = HttpResponse(content, content_type="text/markdown; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{tenant.slug}_handoff_summary.md"'
        return response


class TenantStarterDataPackageView(APIView):
    """Download an in-memory starter data ZIP for the current tenant."""

    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.view"}

    def get(self, request):
        from .onboarding import build_starter_data_package_zip, starter_data_package_manifest

        tenant = get_current_tenant(request)
        manifest = starter_data_package_manifest(tenant)
        response = HttpResponse(build_starter_data_package_zip(tenant), content_type="application/zip")
        response["Content-Disposition"] = f'attachment; filename="{manifest["filename"]}"'
        return response


class PlatformTenantHandoffExportView(APIView):
    """Platform-staff export of a tenant handoff summary."""

    permission_classes = [IsAuthenticated, IsPlatformStaff]

    def get(self, request, tenant_slug):
        from .onboarding import build_tenant_onboarding_handoff, render_handoff_summary_markdown

        tenant = generics.get_object_or_404(Tenant, slug=tenant_slug)
        export_format = (request.query_params.get("format") or "markdown").lower()
        if export_format == "json":
            return Response(build_tenant_onboarding_handoff(tenant))
        content = render_handoff_summary_markdown(tenant)
        response = HttpResponse(content, content_type="text/markdown; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{tenant.slug}_handoff_summary.md"'
        return response


class PlatformTenantStarterDataPackageView(APIView):
    """Platform-staff starter data ZIP for a specific tenant."""

    permission_classes = [IsAuthenticated, IsPlatformStaff]

    def get(self, request, tenant_slug):
        from .onboarding import build_starter_data_package_zip, starter_data_package_manifest

        tenant = generics.get_object_or_404(Tenant, slug=tenant_slug)
        manifest = starter_data_package_manifest(tenant)
        response = HttpResponse(build_starter_data_package_zip(tenant), content_type="application/zip")
        response["Content-Disposition"] = f'attachment; filename="{manifest["filename"]}"'
        return response


class PublicActivationRequestCreateView(APIView):
    """Anonymous self-service request intake. Does not create tenant access."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        from .onboarding import create_activation_request

        serializer = TenantActivationRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            payload = create_activation_request(serializer.validated_data, request=request)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
        return Response(payload, status=status.HTTP_202_ACCEPTED)


class PublicActivationRequestStatusView(APIView):
    """Public status lookup using reference + one-time lookup token."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, public_reference):
        from .onboarding import get_activation_request_public_status

        serializer = TenantActivationRequestStatusLookupSerializer(data={"token": request.query_params.get("token", "")})
        serializer.is_valid(raise_exception=True)
        try:
            return Response(get_activation_request_public_status(public_reference=public_reference, lookup_token=serializer.validated_data["token"]))
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_404_NOT_FOUND)


class PublicActivationRequestIntakeSummaryView(APIView):
    """Public non-sensitive activation request configuration."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        from .onboarding import activation_request_intake_summary

        return Response(activation_request_intake_summary())


class PlatformActivationRequestListView(APIView):
    """Platform staff list of self-service activation requests."""

    permission_classes = [IsAuthenticated, IsPlatformStaff]

    def get(self, request):
        from .onboarding import platform_activation_request_overview

        return Response(platform_activation_request_overview(status_filter=request.query_params.get("status", ""), limit=int(request.query_params.get("limit") or 100)))


class PlatformActivationRequestDetailView(APIView):
    """Platform staff activation request detail."""

    permission_classes = [IsAuthenticated, IsPlatformStaff]

    def get(self, request, request_id):
        from .onboarding import activation_request_payload

        item = generics.get_object_or_404(TenantActivationRequest, pk=request_id)
        return Response(activation_request_payload(item, include_private=True))


class PlatformActivationRequestActionView(APIView):
    """Review or link a self-service activation request."""

    permission_classes = [IsAuthenticated, IsPlatformStaff]

    def post(self, request, request_id):
        from .onboarding import update_activation_request_lifecycle

        item = generics.get_object_or_404(TenantActivationRequest, pk=request_id)
        serializer = TenantActivationRequestActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            payload = update_activation_request_lifecycle(
                item,
                action=serializer.validated_data["action"],
                notes=serializer.validated_data.get("notes", ""),
                tenant_slug=serializer.validated_data.get("tenant_slug", ""),
                actor=request.user,
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(payload)


class PlatformTenantAdminPasswordChangeView(APIView):
    """Platform staff changes the credentials (email and/or password) of any tenant's primary admin user."""

    permission_classes = [IsAuthenticated, IsPlatformStaff]

    def post(self, request, tenant_slug):
        from django.core.exceptions import ObjectDoesNotExist
        from apps.accounts.models import User, TenantUserMembership
        from apps.accounts.auth_security import bump_session_version
        from django.contrib.auth.password_validation import validate_password

        tenant = generics.get_object_or_404(Tenant, slug=tenant_slug)
        try:
            profile = tenant.onboarding_profile
        except ObjectDoesNotExist:
            from .onboarding import ensure_onboarding_profile
            profile = ensure_onboarding_profile(tenant)

        admin_email = profile.primary_admin_email
        if not admin_email:
            # Fallback to active/invited admin membership
            membership = TenantUserMembership.objects.filter(
                tenant=tenant,
                membership_type=TenantUserMembership.MembershipType.ADMIN,
                status=TenantUserMembership.Status.ACTIVE
            ).first()
            if not membership:
                membership = TenantUserMembership.objects.filter(
                    tenant=tenant,
                    membership_type=TenantUserMembership.MembershipType.ADMIN,
                    status=TenantUserMembership.Status.INVITED
                ).first()
            if membership:
                admin_email = membership.user.email
                profile.primary_admin_email = admin_email
                profile.save(update_fields=["primary_admin_email"])

        if not admin_email:
            return Response({"detail": "No primary admin email recorded for this tenant."}, status=status.HTTP_400_BAD_REQUEST)

        new_email = (request.data.get("new_email") or "").strip().lower()
        new_password = request.data.get("new_password")

        user = User.objects.filter(email__iexact=admin_email).first()
        user_created = False
        if not user:
            # If user does not exist, let's create the user dynamically
            target_email = new_email if new_email else admin_email
            if not target_email or "@" not in target_email:
                return Response({"detail": "A valid admin email is required to create the administrator user."}, status=status.HTTP_400_BAD_REQUEST)

            # Check if email is already taken by another user
            if User.objects.filter(email__iexact=target_email).exists():
                return Response({"new_email": ["This email address is already in use by another user."]}, status=status.HTTP_400_BAD_REQUEST)

            target_password = new_password if new_password else "ChangeMe12345!"
            if len(target_password) < 8:
                return Response({"new_password": ["Password must be at least 8 characters long."]}, status=status.HTTP_400_BAD_REQUEST)

            user = User.objects.create(
                email=target_email,
                full_name="Institution Administrator",
                is_active=True
            )
            user.set_password(target_password)
            user.save()
            user_created = True

            # Ensure membership exists and is ACTIVE
            membership, _ = TenantUserMembership.objects.update_or_create(
                tenant=tenant,
                user=user,
                defaults={
                    "status": TenantUserMembership.Status.ACTIVE,
                    "designation": "Master Admin",
                    "membership_type": TenantUserMembership.MembershipType.ADMIN,
                },
            )

            # Ensure TENANT_ADMIN role is assigned
            from apps.rbac.models import Role, MembershipRole
            tenant_admin_role = Role.objects.filter(code="TENANT_ADMIN", tenant__isnull=True).first()
            if tenant_admin_role:
                MembershipRole.objects.get_or_create(membership=membership, role=tenant_admin_role)

            profile.primary_admin_email = target_email
            profile.save(update_fields=["primary_admin_email"])

        updated_fields = []
        if user_created:
            updated_fields.append("email")
            if new_password:
                updated_fields.append("password")
        else:
            # 1. Update email if requested
            if new_email and new_email != user.email:
                # Check if email is already taken by another user
                if User.objects.filter(email__iexact=new_email).exclude(id=user.id).exists():
                    return Response({"new_email": ["This email address is already in use by another user."]}, status=status.HTTP_400_BAD_REQUEST)
                user.email = new_email
                profile.primary_admin_email = new_email
                profile.save(update_fields=["primary_admin_email"])
                user.save(update_fields=["email"])
                updated_fields.append("email")

            # 2. Update password if requested
            if new_password:
                if len(new_password) < 8:
                    return Response({"new_password": ["Password must be at least 8 characters long."]}, status=status.HTTP_400_BAD_REQUEST)
                try:
                    validate_password(new_password, user)
                except Exception as exc:
                    messages = getattr(exc, "messages", [str(exc)])
                    return Response({"new_password": list(messages)}, status=status.HTTP_400_BAD_REQUEST)
                user.set_password(new_password)
                user.save()
                bump_session_version(user)
                updated_fields.append("password")

        if not updated_fields:
            return Response({"detail": "Provide a new email or password to update."}, status=status.HTTP_400_BAD_REQUEST)

        detail_msg = f"Successfully updated {', '.join(updated_fields)} for admin user."
        record(
            "tenant.admin_credentials_changed_by_platform",
            tenant=tenant,
            actor=request.user,
            obj=user,
            after={"email": user.email, "updated_fields": updated_fields},
            request=request,
        )
        return Response({"detail": detail_msg, "email": user.email})

