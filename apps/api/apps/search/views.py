from django.db.models import Count
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import record
from apps.rbac.permissions import HasTenantPermission
from apps.tenants.middleware import get_current_tenant
from apps.public_site.public_access import get_public_tenant_or_raise
from apps.public_site.cache import SHORT_PUBLIC_CACHE_MAX_AGE, public_cache_response
from apps.public_site.public_urls import tenant_public_url
from apps.observability.models import PublicAnalyticsEvent
from apps.observability.services import record_public_analytics_event

from .services import (
    InvalidSearchSourceType,
    PUBLIC_SOURCE_LABELS,
    PUBLIC_SOURCE_TYPES,
    build_search_snippet,
    normalize_public_source_type,
    public_search,
    reindex_tenant,
)

DEFAULT_PUBLIC_SEARCH_LIMIT = 10
MAX_PUBLIC_SEARCH_LIMIT = 50
MAX_PUBLIC_SEARCH_QUERY_LENGTH = 120


class PublicSearchView(APIView):
    """GET /api/v1/public/{tenant_slug}/search/?q=... - no login required."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def _positive_int(self, request, param_name, default, maximum=None):
        raw_value = request.query_params.get(param_name, default)
        try:
            value = int(raw_value)
        except (TypeError, ValueError):
            raise ValueError(f"{param_name} must be a number.")
        if value < 0:
            raise ValueError(f"{param_name} cannot be negative.")
        if param_name == "limit" and value < 1:
            raise ValueError("limit must be at least 1.")
        if maximum is not None:
            value = min(value, maximum)
        return value

    def get(self, request, tenant_slug):
        tenant = get_public_tenant_or_raise(tenant_slug)
        raw_query = request.query_params.get("q", "")
        query = " ".join(str(raw_query).split())[:MAX_PUBLIC_SEARCH_QUERY_LENGTH]
        try:
            source_type = normalize_public_source_type(request.query_params.get("source_type"))
            limit = self._positive_int(
                request,
                "limit",
                DEFAULT_PUBLIC_SEARCH_LIMIT,
                maximum=MAX_PUBLIC_SEARCH_LIMIT,
            )
            offset = self._positive_int(request, "offset", 0)
        except InvalidSearchSourceType:
            return Response(
                {
                    "detail": "Unsupported public search source_type.",
                    "allowed_source_types": ["all", *PUBLIC_SOURCE_TYPES],
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        unfiltered_entries = public_search(tenant, query)
        total_unfiltered = unfiltered_entries.count()
        counts_by_type = {
            row["source_type"]: row["count"]
            for row in unfiltered_entries.values("source_type").annotate(count=Count("id"))
        }
        source_type_options = [
            {"key": "all", "label": "All", "count": total_unfiltered},
            *[
                {
                    "key": source_key,
                    "label": PUBLIC_SOURCE_LABELS.get(source_key, source_key),
                    "count": counts_by_type.get(source_key, 0),
                }
                for source_key in PUBLIC_SOURCE_TYPES
            ],
        ]

        entries = public_search(tenant, query, source_type=source_type)
        total_filtered = entries.count()
        paged_entries = list(entries[offset : offset + limit])
        next_offset = offset + limit if offset + limit < total_filtered else None
        previous_offset = max(offset - limit, 0) if offset > 0 else None

        record_public_analytics_event(
            tenant=tenant,
            event_type=PublicAnalyticsEvent.EventType.SEARCH,
            request=request,
            path="/search",
            canonical_url=tenant_public_url(tenant, "search"),
            source_type="public_search",
            title="Public search",
            search_query=query,
            search_source_type=source_type or "all",
            result_count=total_filtered,
            metadata={"unfiltered_count": total_unfiltered, "limit": limit, "offset": offset},
        )
        payload = {
            "tenant": {"slug": tenant.slug, "name": tenant.name},
            "query": query,
            "source_type": source_type or "all",
            "source_types": source_type_options,
            "pagination": {
                "count": total_filtered,
                "unfiltered_count": total_unfiltered,
                "limit": limit,
                "offset": offset,
                "next_offset": next_offset,
                "previous_offset": previous_offset,
            },
            "results": [
                {
                    "title": entry.title,
                    "snippet": build_search_snippet(entry.body_text, query),
                    "source_type": entry.source_type,
                    "source_label": PUBLIC_SOURCE_LABELS.get(entry.source_type, entry.source_type),
                    "public_url": entry.public_url,
                }
                for entry in paged_entries
            ],
        }
        return public_cache_response(payload, max_age=SHORT_PUBLIC_CACHE_MAX_AGE)


class ReindexView(APIView):
    """POST /api/v1/search/reindex/ - rebuild the current tenant's public index."""

    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "search.reindex"}

    def post(self, request):
        tenant = get_current_tenant(request)
        count = reindex_tenant(tenant)
        record("search.reindexed", tenant=tenant, actor=request.user, request=request)
        return Response({"indexed": count})
