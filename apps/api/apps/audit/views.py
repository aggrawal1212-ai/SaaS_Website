from collections import Counter
from datetime import timedelta

from django.http import HttpResponse
from django.db.models import Q
from django.utils import timezone
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.rbac.permissions import HasTenantPermission
from apps.tenants.middleware import get_current_tenant

from .models import AuditLog
from .exports import audit_logs_xlsx_bytes
from .serializers import AuditLogSerializer
from .services import (
    ACTION_CATEGORY_CATALOG,
    audit_category_for_action,
    audit_log_catalog_payload,
    audit_retention_policy_payload,
    audit_risk_for_action,
)


class AuditLogCatalogView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "audit.view_tenant"}

    def get(self, request):
        return Response(audit_log_catalog_payload())


class AuditLogListView(generics.ListAPIView):
    """Tenant-scoped activity log.

    The tenant is resolved server-side from the host or single active user
    membership. The frontend cannot request another tenant's audit trail.
    """

    serializer_class = AuditLogSerializer
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "audit.view_tenant"}

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = (
            AuditLog.objects.filter(tenant=tenant)
            .select_related("tenant", "actor_user")
            .order_by("-created_at")
        )
        return _filter_queryset(queryset, self.request.query_params)


class AuditLogExportXlsxView(APIView):
    """Read-only tenant-scoped audit log export.

    This endpoint intentionally reuses the same filters as the list/summary
    endpoints and never accepts tenant identifiers from the client.
    """

    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "audit.view_tenant"}

    def get(self, request):
        tenant = get_current_tenant(request)
        queryset = AuditLog.objects.filter(tenant=tenant).select_related("tenant", "actor_user")
        queryset = _filter_queryset(queryset, request.query_params)
        response = HttpResponse(
            audit_logs_xlsx_bytes(queryset),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="tenant-audit-logs.xlsx"'
        return response


class AuditRetentionPolicyView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "audit.view_tenant"}

    def get(self, request):
        return Response(audit_retention_policy_payload(tenant=get_current_tenant(request)))


class AuditSummaryView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "audit.view_tenant"}

    def get(self, request):
        tenant = get_current_tenant(request)
        queryset = AuditLog.objects.filter(tenant=tenant).select_related("actor_user")
        filtered = _filter_queryset(queryset, request.query_params)
        now = timezone.now()
        last_7_days = filtered.filter(created_at__gte=now - timedelta(days=7)).count()
        last_30_days = filtered.filter(created_at__gte=now - timedelta(days=30)).count()

        actions = Counter(filtered.values_list("action", flat=True))
        object_types = Counter(filtered.exclude(object_type="").values_list("object_type", flat=True))
        categories = Counter()
        risks = Counter()
        website_builder_count = 0
        critical_recent_count = 0
        for action, created_at in filtered.values_list("action", "created_at"):
            category = audit_category_for_action(action)["key"]
            risk = audit_risk_for_action(action)
            categories[category] += 1
            risks[risk] += 1
            if category == "website":
                website_builder_count += 1
            if risk == "critical" and created_at >= now - timedelta(days=30):
                critical_recent_count += 1

        actor_counts = Counter()
        for email, name in filtered.exclude(actor_user__isnull=True).values_list(
            "actor_user__email", "actor_user__full_name"
        ):
            label = name or email
            actor_counts[label] += 1

        latest = filtered.order_by("-created_at").first()
        latest_payload = AuditLogSerializer(latest).data if latest else None
        recent_critical = [
            AuditLogSerializer(row).data
            for row in filtered.order_by("-created_at")[:50]
            if audit_risk_for_action(row.action) == "critical"
        ][:5]

        return Response(
            {
                "total_logs": filtered.count(),
                "last_7_days": last_7_days,
                "last_30_days": last_30_days,
                "website_builder_count": website_builder_count,
                "critical_last_30_days": critical_recent_count,
                "action_counts": _counter_rows(actions),
                "object_type_counts": _counter_rows(object_types),
                "actor_counts": _counter_rows(actor_counts),
                "category_counts": _counter_rows(categories),
                "risk_counts": _counter_rows(risks),
                "latest_activity": latest_payload,
                "recent_critical_activity": recent_critical,
            }
        )


def _filter_queryset(queryset, params):
    action = (params.get("action") or "").strip()
    if action:
        queryset = queryset.filter(action=action)

    category = (params.get("category") or "").strip()
    if category:
        prefixes = ACTION_CATEGORY_CATALOG.get(category, {}).get("prefixes", [])
        if prefixes:
            q_obj = Q()
            for prefix in prefixes:
                q_obj |= Q(action__startswith=prefix)
            queryset = queryset.filter(q_obj)
        elif category == "system":
            all_prefixes = [prefix for item in ACTION_CATEGORY_CATALOG.values() for prefix in item.get("prefixes", [])]
            q_obj = Q()
            for prefix in all_prefixes:
                q_obj |= Q(action__startswith=prefix)
            queryset = queryset.exclude(q_obj) if all_prefixes else queryset

    risk = (params.get("risk") or "").strip()
    if risk:
        queryset = _filter_by_risk(queryset, risk)

    object_type = (params.get("object_type") or "").strip()
    if object_type:
        queryset = queryset.filter(object_type=object_type)

    actor = (params.get("actor") or "").strip()
    if actor:
        queryset = queryset.filter(
            Q(actor_user__email__icontains=actor) | Q(actor_user__full_name__icontains=actor)
        )

    object_id = (params.get("object_id") or "").strip()
    if object_id:
        queryset = queryset.filter(object_id=object_id)

    start = (params.get("start") or "").strip()
    if start:
        queryset = queryset.filter(created_at__date__gte=start)

    end = (params.get("end") or "").strip()
    if end:
        queryset = queryset.filter(created_at__date__lte=end)

    q = (params.get("q") or "").strip()
    if q:
        queryset = queryset.filter(
            Q(action__icontains=q)
            | Q(object_type__icontains=q)
            | Q(actor_user__email__icontains=q)
            | Q(actor_user__full_name__icontains=q)
            | Q(ip_address__icontains=q)
            | Q(user_agent__icontains=q)
        )

    return queryset


def _filter_by_risk(queryset, risk: str):
    from .services import CRITICAL_KEYWORDS, HIGH_KEYWORDS, LOW_KEYWORDS

    keyword_map = {
        "critical": CRITICAL_KEYWORDS,
        "high": HIGH_KEYWORDS,
        "low": LOW_KEYWORDS,
    }
    if risk == "medium":
        excluded = Q()
        for keywords in keyword_map.values():
            for keyword in keywords:
                excluded |= Q(action__icontains=keyword)
        return queryset.exclude(excluded)
    q_obj = Q()
    for keyword in keyword_map.get(risk, []):
        q_obj |= Q(action__icontains=keyword)
    return queryset.filter(q_obj) if q_obj else queryset


def _counter_rows(counter):
    return [{"label": label, "count": count} for label, count in counter.most_common(12)]
