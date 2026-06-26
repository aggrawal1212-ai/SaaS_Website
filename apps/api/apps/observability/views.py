from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.rbac.permissions import HasTenantPermission, IsPlatformStaff
from apps.tenants.middleware import get_current_tenant

from .models import AlertEvent, BackgroundJobMetric, ErrorEvent, PublicAnalyticsEvent, RequestMetric, SupportAccessGrant, SupportNote
from .serializers import (
    AlertEventSerializer,
    BackgroundJobMetricSerializer,
    ErrorEventSerializer,
    PublicAnalyticsEventSerializer,
    RequestMetricSerializer,
    SupportAccessGrantSerializer,
    SupportNoteSerializer,
)
from .services import (
    alerts_payload,
    api_latency_payload,
    background_job_payload,
    error_tracking_payload,
    platform_tenant_health_overview,
    evaluate_health_alerts_for_tenant,
    platform_support_overview,
    public_analytics_overview,
    support_tenant_detail,
    support_notes_payload,
    support_access_grants_payload,
    create_support_note,
    update_support_note,
    create_support_access_grant,
    update_support_access_grant,
    update_alert_event_status,
    update_error_event_status,
    recent_error_events_payload,
    recent_public_analytics_events_payload,
    record_public_analytics_event,
    tenant_health_report,
)


class TenantHealthView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        return Response(tenant_health_report(get_current_tenant(request)))


class TenantApiLatencySummaryView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        return Response(api_latency_payload(get_current_tenant(request)))


class TenantErrorSummaryView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        return Response(error_tracking_payload(get_current_tenant(request)))


class TenantBackgroundJobSummaryView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        return Response(background_job_payload(get_current_tenant(request)))


class TenantErrorEventListView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        status = (request.query_params.get("status") or "open").strip()
        limit = _limit(request.query_params.get("limit"), default=25, maximum=100)
        return Response(recent_error_events_payload(get_current_tenant(request), limit=limit, status=status))


class TenantAlertListView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        status = (request.query_params.get("status") or "open").strip()
        limit = _limit(request.query_params.get("limit"), default=25, maximum=100)
        return Response(alerts_payload(get_current_tenant(request), limit=limit, status=status))


class TenantErrorEventDetailView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"PATCH": "website.health.view"}

    def patch(self, request, event_id):
        try:
            event = update_error_event_status(
                tenant=get_current_tenant(request),
                event_id=event_id,
                actor=request.user,
                status=request.data.get("status") or ErrorEvent.Status.RESOLVED,
                note=request.data.get("note") or "",
                request=request,
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=404 if "not found" in str(exc).lower() else 400)
        return Response(ErrorEventSerializer(event).data)


class TenantAlertEventDetailView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"PATCH": "website.health.view"}

    def patch(self, request, alert_id):
        try:
            alert = update_alert_event_status(
                tenant=get_current_tenant(request),
                alert_id=alert_id,
                actor=request.user,
                status=request.data.get("status") or AlertEvent.Status.ACKNOWLEDGED,
                note=request.data.get("note") or "",
                request=request,
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=404 if "not found" in str(exc).lower() else 400)
        return Response(AlertEventSerializer(alert).data)


class TenantAlertEvaluateView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "website.health.view"}

    def post(self, request):
        return Response(evaluate_health_alerts_for_tenant(tenant=get_current_tenant(request), actor=request.user, request=request))


class TenantRequestMetricListView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        tenant = get_current_tenant(request)
        limit = _limit(request.query_params.get("limit"), default=25, maximum=100)
        queryset = RequestMetric.objects.filter(tenant=tenant).select_related("tenant", "actor_user").order_by("-created_at")[:limit]
        return Response({"results": RequestMetricSerializer(queryset, many=True).data})


class TenantBackgroundJobMetricListView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        tenant = get_current_tenant(request)
        limit = _limit(request.query_params.get("limit"), default=25, maximum=100)
        queryset = BackgroundJobMetric.objects.filter(tenant=tenant).select_related("tenant").order_by("-created_at")[:limit]
        return Response({"results": BackgroundJobMetricSerializer(queryset, many=True).data})


class PublicAnalyticsTrackView(APIView):
    """Anonymous public analytics collector for browser-side events.

    Server-side public endpoints also emit analytics directly. This collector is
    for client-side interactions such as custom-domain page views after frontend
    rewrites, external-link clicks, and future download button instrumentation.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, tenant_slug):
        from apps.public_site.public_access import get_public_tenant_or_raise

        tenant = get_public_tenant_or_raise(tenant_slug)
        event = record_public_analytics_event(
            tenant=tenant,
            event_type=request.data.get("event_type") or PublicAnalyticsEvent.EventType.CUSTOM,
            request=request,
            path=request.data.get("path") or "",
            canonical_url=request.data.get("canonical_url") or "",
            source_type=request.data.get("source_type") or "",
            source_id=request.data.get("source_id") or None,
            source_slug=request.data.get("source_slug") or "",
            title=request.data.get("title") or "",
            search_query=request.data.get("search_query") or "",
            search_source_type=request.data.get("search_source_type") or "",
            result_count=request.data.get("result_count") or 0,
            metadata=request.data.get("metadata") if isinstance(request.data.get("metadata"), dict) else {},
        )
        return Response({"recorded": event is not None}, status=202)


class TenantPublicAnalyticsSummaryView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        days = _limit(request.query_params.get("days"), default=30, maximum=365)
        return Response(public_analytics_overview(get_current_tenant(request), days=days))


class TenantPublicAnalyticsEventListView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "website.health.view"}

    def get(self, request):
        tenant = get_current_tenant(request)
        limit = _limit(request.query_params.get("limit"), default=25, maximum=100)
        event_type = (request.query_params.get("event_type") or "").strip()
        return Response(recent_public_analytics_events_payload(tenant, limit=limit, event_type=event_type))


class PlatformTenantHealthOverviewView(APIView):
    permission_classes = [IsPlatformStaff]

    def get(self, request):
        limit = _limit(request.query_params.get("limit"), default=50, maximum=200)
        return Response(platform_tenant_health_overview(limit=limit))


class PlatformSupportOverviewView(APIView):
    permission_classes = [IsPlatformStaff]

    def get(self, request):
        limit = _limit(request.query_params.get("limit"), default=50, maximum=200)
        return Response(platform_support_overview(limit=limit))


class PlatformSupportTenantDetailView(APIView):
    permission_classes = [IsPlatformStaff]

    def get(self, request, tenant_slug):
        from apps.tenants.models import Tenant

        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            return Response({"detail": "Institution was not found."}, status=404)
        return Response(support_tenant_detail(tenant))


class PlatformSupportTenantNotesView(APIView):
    permission_classes = [IsPlatformStaff]

    def get(self, request, tenant_slug):
        from apps.tenants.models import Tenant

        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            return Response({"detail": "Institution was not found."}, status=404)
        status = (request.query_params.get("status") or "").strip()
        limit = _limit(request.query_params.get("limit"), default=25, maximum=100)
        return Response(support_notes_payload(tenant, limit=limit, status=status))

    def post(self, request, tenant_slug):
        from apps.tenants.models import Tenant

        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            return Response({"detail": "Institution was not found."}, status=404)
        try:
            note = create_support_note(tenant=tenant, actor=request.user, data=request.data, request=request)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(SupportNoteSerializer(note).data, status=201)


class PlatformSupportNoteDetailView(APIView):
    permission_classes = [IsPlatformStaff]

    def patch(self, request, note_id):
        note = SupportNote.objects.filter(id=note_id).select_related("tenant", "author_user").first()
        if note is None:
            return Response({"detail": "Support note was not found."}, status=404)
        try:
            update_support_note(note=note, actor=request.user, data=request.data, request=request)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(SupportNoteSerializer(note).data)


class PlatformSupportAccessGrantListView(APIView):
    permission_classes = [IsPlatformStaff]

    def get(self, request, tenant_slug):
        from apps.tenants.models import Tenant

        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            return Response({"detail": "Institution was not found."}, status=404)
        status = (request.query_params.get("status") or "").strip()
        limit = _limit(request.query_params.get("limit"), default=25, maximum=100)
        return Response(support_access_grants_payload(tenant, limit=limit, status=status))

    def post(self, request, tenant_slug):
        from apps.tenants.models import Tenant

        tenant = Tenant.objects.filter(slug=tenant_slug).first()
        if tenant is None:
            return Response({"detail": "Institution was not found."}, status=404)
        try:
            grant = create_support_access_grant(tenant=tenant, actor=request.user, data=request.data, request=request)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(SupportAccessGrantSerializer(grant).data, status=201)


class PlatformSupportAccessGrantDetailView(APIView):
    permission_classes = [IsPlatformStaff]

    def patch(self, request, grant_id):
        grant = SupportAccessGrant.objects.filter(id=grant_id).select_related("tenant", "requested_by", "approved_by", "revoked_by").first()
        if grant is None:
            return Response({"detail": "Support access grant was not found."}, status=404)
        try:
            update_support_access_grant(grant=grant, actor=request.user, data=request.data, request=request)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(SupportAccessGrantSerializer(grant).data)


def _limit(raw_value, *, default: int, maximum: int) -> int:
    try:
        value = int(raw_value or default)
    except (TypeError, ValueError):
        value = default
    return max(1, min(value, maximum))
