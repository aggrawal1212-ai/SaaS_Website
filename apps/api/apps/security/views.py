from rest_framework import status
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.rbac.permissions import HasTenantPermission, IsPlatformStaff
from apps.tenants.middleware import get_current_tenant
from apps.tenants.models import Tenant

from .models import CspViolationReport, DataSubjectRequest, DependencyScanRun, PrivacyPurposeRecord, SecurityControlAssessment, SecurityIncident
from .serializers import CspViolationReportSerializer, DataSubjectRequestSerializer, DependencyScanRunSerializer, PrivacyPurposeRecordSerializer, SecurityControlAssessmentSerializer, SecurityIncidentSerializer
from .services import (
    configuration_security_report,
    csp_report_summary,
    create_data_subject_request,
    create_privacy_purpose,
    create_security_incident,
    dependency_scan_summary,
    platform_security_privacy_overview,
    production_environment_checklist,
    production_hardening_closeout_report,
    record_csp_violation_report,
    run_dependency_scan,
    security_closeout_report,
    privacy_inventory_payload,
    seed_privacy_purposes,
    seed_security_controls,
    security_header_policy_payload,
    tenant_security_privacy_overview,
    update_data_subject_request,
    update_privacy_purpose,
    update_security_control,
    update_csp_violation_report,
    update_security_incident,
)



class CspReportParser(JSONParser):
    media_type = "application/csp-report"


class ReportsJsonParser(JSONParser):
    media_type = "application/reports+json"


def _tenant_by_slug(slug):
    return Tenant.objects.filter(slug=slug).first()


def _limit(value, *, default=100, maximum=500):
    try:
        parsed = int(value or default)
    except (TypeError, ValueError):
        parsed = default
    return max(1, min(maximum, parsed))


class TenantSecurityPrivacySummaryView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "security.view", "POST": "security.manage"}

    def get(self, request):
        return Response(tenant_security_privacy_overview(tenant=get_current_tenant(request)))

    def post(self, request):
        tenant = get_current_tenant(request)
        seeded_controls = seed_security_controls(tenant=tenant, actor=request.user)
        seeded_purposes = seed_privacy_purposes(tenant=tenant, actor=request.user)
        return Response({
            "seeded_controls": len(seeded_controls),
            "seeded_privacy_purposes": len(seeded_purposes),
            "summary": tenant_security_privacy_overview(tenant=tenant),
        }, status=status.HTTP_201_CREATED)


class TenantSecurityControlsView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "security.view"}

    def get(self, request):
        tenant = get_current_tenant(request)
        queryset = SecurityControlAssessment.objects.filter(tenant=tenant).order_by("category", "control_key")
        return Response({"results": SecurityControlAssessmentSerializer(queryset, many=True).data})


class TenantSecurityControlUpdateView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"PATCH": "security.manage"}

    def patch(self, request, control_id):
        tenant = get_current_tenant(request)
        control = SecurityControlAssessment.objects.filter(id=control_id, tenant=tenant).first()
        if control is None:
            return Response({"detail": "Security control was not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(SecurityControlAssessmentSerializer(update_security_control(control, actor=request.user, data=request.data)).data)


class TenantPrivacyInventoryView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "privacy.view", "POST": "privacy.manage"}

    def get(self, request):
        return Response(privacy_inventory_payload(tenant=get_current_tenant(request)))

    def post(self, request):
        tenant = get_current_tenant(request)
        obj = create_privacy_purpose(tenant=tenant, actor=request.user, data=request.data)
        return Response(PrivacyPurposeRecordSerializer(obj).data, status=status.HTTP_201_CREATED)


class TenantPrivacyPurposeUpdateView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"PATCH": "privacy.manage"}

    def patch(self, request, purpose_id):
        tenant = get_current_tenant(request)
        obj = PrivacyPurposeRecord.objects.for_tenant(tenant).filter(id=purpose_id).first()
        if obj is None:
            return Response({"detail": "Privacy purpose was not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(PrivacyPurposeRecordSerializer(update_privacy_purpose(obj, actor=request.user, data=request.data)).data)


class TenantDataSubjectRequestListView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "privacy.view", "POST": "privacy.manage"}

    def get(self, request):
        tenant = get_current_tenant(request)
        queryset = DataSubjectRequest.objects.for_tenant(tenant).order_by("-created_at")
        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        return Response({"results": DataSubjectRequestSerializer(queryset[:_limit(request.query_params.get('limit'))], many=True).data})

    def post(self, request):
        tenant = get_current_tenant(request)
        try:
            obj = create_data_subject_request(tenant=tenant, actor=request.user, data=request.data)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(DataSubjectRequestSerializer(obj).data, status=status.HTTP_201_CREATED)


class TenantDataSubjectRequestUpdateView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"PATCH": "privacy.manage"}

    def patch(self, request, request_id):
        tenant = get_current_tenant(request)
        obj = DataSubjectRequest.objects.for_tenant(tenant).filter(id=request_id).first()
        if obj is None:
            return Response({"detail": "Privacy request was not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(DataSubjectRequestSerializer(update_data_subject_request(obj, actor=request.user, data=request.data)).data)


class TenantSecurityIncidentListView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "security.view", "POST": "security.manage"}

    def get(self, request):
        tenant = get_current_tenant(request)
        queryset = SecurityIncident.objects.filter(tenant=tenant).order_by("-created_at")
        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        return Response({"results": SecurityIncidentSerializer(queryset[:_limit(request.query_params.get('limit'))], many=True).data})

    def post(self, request):
        tenant = get_current_tenant(request)
        try:
            obj = create_security_incident(tenant=tenant, actor=request.user, data=request.data)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(SecurityIncidentSerializer(obj).data, status=status.HTTP_201_CREATED)


class TenantSecurityIncidentUpdateView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"PATCH": "security.manage"}

    def patch(self, request, incident_id):
        tenant = get_current_tenant(request)
        obj = SecurityIncident.objects.filter(id=incident_id, tenant=tenant).first()
        if obj is None:
            return Response({"detail": "Security incident was not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(SecurityIncidentSerializer(update_security_incident(obj, actor=request.user, data=request.data)).data)


class SecurityHeadersPolicyView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "security.view"}

    def get(self, request):
        return Response(security_header_policy_payload())


class PlatformSecurityPrivacyOverviewView(APIView):
    permission_classes = [IsPlatformStaff]

    def get(self, request):
        return Response(platform_security_privacy_overview(limit=_limit(request.query_params.get("limit"), default=100, maximum=500)))

    def post(self, request):
        controls = seed_security_controls(actor=request.user)
        return Response({"seeded_controls": len(controls), "summary": platform_security_privacy_overview()}, status=status.HTTP_201_CREATED)


class PlatformSecurityConfigurationView(APIView):
    permission_classes = [IsPlatformStaff]

    def get(self, request):
        return Response(configuration_security_report())


class PlatformTenantSecurityPrivacyDetailView(APIView):
    permission_classes = [IsPlatformStaff]

    def get(self, request, tenant_slug):
        tenant = _tenant_by_slug(tenant_slug)
        if tenant is None:
            return Response({"detail": "Institution was not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(tenant_security_privacy_overview(tenant=tenant))

    def post(self, request, tenant_slug):
        tenant = _tenant_by_slug(tenant_slug)
        if tenant is None:
            return Response({"detail": "Institution was not found."}, status=status.HTTP_404_NOT_FOUND)
        seeded_controls = seed_security_controls(tenant=tenant, actor=request.user)
        seeded_purposes = seed_privacy_purposes(tenant=tenant, actor=request.user)
        return Response({
            "seeded_controls": len(seeded_controls),
            "seeded_privacy_purposes": len(seeded_purposes),
            "summary": tenant_security_privacy_overview(tenant=tenant),
        }, status=status.HTTP_201_CREATED)


class CspViolationReportView(APIView):
    parser_classes = [JSONParser, CspReportParser, ReportsJsonParser]
    required_permission = {"GET": "security.view", "PATCH": "security.manage"}

    def get_permissions(self):
        if self.request.method == "POST":
            return [AllowAny()]
        return [HasTenantPermission()]

    def get(self, request):
        tenant = get_current_tenant(request)
        days = request.query_params.get("days")
        limit = _limit(request.query_params.get("limit"), default=100, maximum=500)
        return Response(csp_report_summary(tenant=tenant, days=int(days) if days else None, limit=limit))

    def post(self, request):
        from django.conf import settings

        if not getattr(settings, "SECURITY_CSP_REPORTS_ENABLED", True):
            return Response({"detail": "CSP report collection is disabled."}, status=status.HTTP_404_NOT_FOUND)
        tenant = get_current_tenant(request)
        payloads = request.data if isinstance(request.data, list) else [request.data]
        reports = [record_csp_violation_report(request=request, tenant=tenant, payload=payload) for payload in payloads]
        return Response({"status": "accepted", "count": len(reports), "ids": [str(item.id) for item in reports]}, status=status.HTTP_202_ACCEPTED)


class TenantCspViolationReportUpdateView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"PATCH": "security.manage"}

    def patch(self, request, report_id):
        tenant = get_current_tenant(request)
        obj = CspViolationReport.objects.filter(id=report_id, tenant=tenant).first()
        if obj is None:
            return Response({"detail": "CSP report was not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(CspViolationReportSerializer(update_csp_violation_report(obj, actor=request.user, data=request.data)).data)


class PlatformDependencyScanView(APIView):
    permission_classes = [IsPlatformStaff]

    def get(self, request):
        return Response(dependency_scan_summary(limit=_limit(request.query_params.get("limit"), default=50, maximum=200)))

    def post(self, request):
        scan_type = request.data.get("scan_type") or DependencyScanRun.ScanType.ALL
        execute = bool(request.data.get("execute", False))
        obj = run_dependency_scan(scan_type=scan_type, actor=request.user, execute=execute)
        return Response(DependencyScanRunSerializer(obj).data, status=status.HTTP_201_CREATED)


class PlatformSecurityCloseoutView(APIView):
    permission_classes = [IsPlatformStaff]

    def get(self, request):
        tenant_slug = request.query_params.get("tenant")
        tenant = None
        if tenant_slug:
            tenant = _tenant_by_slug(tenant_slug)
            if tenant is None:
                return Response({"detail": "Institution was not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(security_closeout_report(tenant=tenant))

class PlatformProductionEnvironmentChecklistView(APIView):
    permission_classes = [IsPlatformStaff]

    def get(self, request):
        strict_param = request.query_params.get("strict")
        strict = None if strict_param is None else strict_param.lower() in {"1", "true", "yes"}
        return Response(production_environment_checklist(strict=strict))


class PlatformProductionCloseoutView(APIView):
    permission_classes = [IsPlatformStaff]

    def get(self, request):
        tenant_slug = request.query_params.get("tenant")
        tenant = None
        if tenant_slug:
            tenant = _tenant_by_slug(tenant_slug)
            if tenant is None:
                return Response({"detail": "Institution was not found."}, status=status.HTTP_404_NOT_FOUND)
        strict_param = request.query_params.get("strict")
        strict = None if strict_param is None else strict_param.lower() in {"1", "true", "yes"}
        include_launch = request.query_params.get("include_launch", "1").lower() not in {"0", "false", "no"}
        return Response(production_hardening_closeout_report(tenant=tenant, strict=strict, include_launch=include_launch))

