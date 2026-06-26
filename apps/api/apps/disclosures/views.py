from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.documents.models import FileAsset
from apps.rbac.permissions import HasTenantPermission
from apps.accounts.subadmin_access import assert_file_asset_in_subadmin_scope, filter_disclosure_items_for_subadmin
from apps.tenants.middleware import get_current_tenant
from apps.public_site.public_access import get_public_tenant_or_raise
from apps.public_site.cache import public_cache_response
from apps.observability.models import PublicAnalyticsEvent
from apps.observability.services import record_public_analytics_event

from . import services
from .models import ComplianceFramework, DisclosureSection, TenantDisclosureItem, TenantDisclosureVersion
from .serializers import (
    AssignmentSerializer,
    ComplianceFrameworkSerializer,
    DraftSerializer,
    EvidenceLifecycleSerializer,
    ItemDetailSerializer,
    ItemSerializer,
    SectionSerializer,
    VersionSerializer,
)


def _tenant_public_url_for_payload(tenant, path: str = "") -> str:
    from apps.public_site.public_urls import tenant_public_url

    return tenant_public_url(tenant, path)


class ComplianceFrameworkListView(generics.ListAPIView):
    serializer_class = ComplianceFrameworkSerializer
    permission_classes = [HasTenantPermission]
    required_permission = "disclosures.view"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        return services.compliance_framework_registry(tenant)


class SectionListView(generics.ListAPIView):
    serializer_class = SectionSerializer
    permission_classes = [HasTenantPermission]
    required_permission = "disclosures.view"
    queryset = DisclosureSection.objects.all()


class ItemListView(generics.ListAPIView):
    serializer_class = ItemSerializer
    permission_classes = [HasTenantPermission]
    required_permission = "disclosures.view"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = (
            TenantDisclosureItem.objects.for_tenant(tenant)
            .select_related(
                "definition__section",
                "definition__section__framework",
                "current_version",
                "assigned_owner_membership__user",
                "assigned_reviewer_membership__user",
                "assignment_updated_by",
            )
            .prefetch_related("versions")
            .order_by("definition__section__sequence", "definition__sequence")
        )
        return filter_disclosure_items_for_subadmin(self.request.user, tenant, queryset)


class _ItemViewMixin:
    def get_item(self):
        tenant = get_current_tenant(self.request)
        queryset = TenantDisclosureItem.objects.for_tenant(tenant).select_related(
            "definition__section",
            "definition__section__framework",
            "current_version",
            "assigned_owner_membership__user",
            "assigned_reviewer_membership__user",
            "assignment_updated_by",
        )
        return get_object_or_404(
            filter_disclosure_items_for_subadmin(self.request.user, tenant, queryset),
            pk=self.kwargs["pk"],
        )


class ItemDetailView(_ItemViewMixin, APIView):
    permission_classes = [HasTenantPermission]
    required_permission = "disclosures.view"

    def get(self, request, pk):
        return Response(ItemDetailSerializer(self.get_item()).data)


class RevisionTimelineView(_ItemViewMixin, APIView):
    permission_classes = [HasTenantPermission]
    required_permission = "disclosures.view"

    def get(self, request, pk):
        return Response(services.disclosure_revision_timeline(self.get_item()))


class AssignmentView(_ItemViewMixin, APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {
        "GET": "disclosures.view",
        "PATCH": "disclosures.assign",
        "PUT": "disclosures.assign",
        "DELETE": "disclosures.assign",
    }

    def get(self, request, pk):
        return Response(ItemSerializer(self.get_item()).data)

    def patch(self, request, pk):
        serializer = AssignmentSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        item = services.update_assignment(
            self.get_item(),
            request.user,
            serializer.validated_data,
            request=request,
        )
        return Response(ItemSerializer(item).data)

    def put(self, request, pk):
        return self.patch(request, pk)

    def delete(self, request, pk):
        item = services.clear_assignment(self.get_item(), request.user, request=request)
        return Response(ItemSerializer(item).data)




class EvidenceLifecycleView(_ItemViewMixin, APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {
        "GET": "disclosures.view",
        "PATCH": "disclosures.edit",
        "PUT": "disclosures.edit",
    }

    def get(self, request, pk, document_id):
        item = self.get_item()
        document = services._tenant_item_document(item, document_id)
        return Response(services._evidence_document_row(document, document.version))

    def patch(self, request, pk, document_id):
        serializer = EvidenceLifecycleSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        document = services.update_evidence_lifecycle(
            self.get_item(),
            document_id,
            request.user,
            serializer.validated_data,
            request=request,
        )
        return Response(services._evidence_document_row(document, document.version))

    def put(self, request, pk, document_id):
        return self.patch(request, pk, document_id)


class AssignedToMeView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = "disclosures.view"

    def get(self, request):
        tenant = get_current_tenant(request)
        return Response(services.assigned_to_user(tenant, request.user))


class DraftView(_ItemViewMixin, APIView):
    """PUT/PATCH creates or updates the working draft version."""

    permission_classes = [HasTenantPermission]
    required_permission = {"PUT": "disclosures.edit", "PATCH": "disclosures.edit"}

    def patch(self, request, pk):
        serializer = DraftSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        version = services.upsert_draft(
            self.get_item(), request.user, serializer.validated_data, request=request
        )
        return Response(VersionSerializer(version).data)

    def put(self, request, pk):
        return self.patch(request, pk)


class DraftDocumentView(_ItemViewMixin, APIView):
    """POST attaches an uploaded file to the item's working draft."""

    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "disclosures.edit"}

    def post(self, request, pk):
        item = self.get_item()
        file_asset_id = request.data.get("file_asset_id")
        if file_asset_id:
            asset = get_object_or_404(FileAsset.objects.filter(tenant=item.tenant), pk=file_asset_id)
            assert_file_asset_in_subadmin_scope(request.user, item.tenant, asset)
        document = services.attach_document(
            item,
            request.user,
            file_asset_id,
            label=request.data.get("document_label", ""),
            is_primary=bool(request.data.get("is_primary", False)),
            request=request,
        )
        return Response(
            {
                "id": str(document.id),
                "document_label": document.document_label,
                "is_primary": document.is_primary,
                "file_asset_id": str(document.file_asset_id),
                "version_id": str(document.version_id),
            },
            status=201,
        )


class _ItemActionView(_ItemViewMixin, APIView):
    permission_classes = [HasTenantPermission]
    service = None

    def post(self, request, pk):
        item = self.get_item()
        item = self.run(item, request)
        return Response(ItemSerializer(item).data)


class SubmitView(_ItemActionView):
    required_permission = {"POST": "disclosures.submit"}

    def run(self, item, request):
        return services.submit(item, request.user, request=request)


class RequestChangesView(_ItemActionView):
    required_permission = {"POST": "disclosures.request_changes"}

    def run(self, item, request):
        return services.request_changes(
            item, request.user, remarks=request.data.get("remarks", ""), request=request
        )


class ApproveView(_ItemActionView):
    required_permission = {"POST": "disclosures.approve"}

    def run(self, item, request):
        return services.approve(item, request.user, request=request)


class PublishView(_ItemActionView):
    required_permission = {"POST": "disclosures.publish"}

    def run(self, item, request):
        return services.publish(item, request.user, request=request)


class MarkNotApplicableView(_ItemActionView):
    required_permission = {"POST": "disclosures.mark_not_applicable"}

    def run(self, item, request):
        return services.mark_not_applicable(
            item, request.user, reason=request.data.get("reason", ""), request=request
        )


class ReopenApplicableView(_ItemActionView):
    required_permission = {"POST": "disclosures.mark_not_applicable"}

    def run(self, item, request):
        return services.reopen_applicable(item, request.user, request=request)


class WorkflowQueueView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = "disclosures.view"

    def get(self, request):
        tenant = get_current_tenant(request)
        return Response(services.workflow_queue(tenant))


class ComplianceReportView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = "disclosures.view"

    def get(self, request):
        tenant = get_current_tenant(request)
        return Response(services.compliance_report(tenant))


class ComplianceReviewView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = "disclosures.view"

    def get(self, request):
        tenant = get_current_tenant(request)
        return Response(services.compliance_review(tenant))


class ComplianceDashboardView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = "disclosures.view"

    def get(self, request):
        tenant = get_current_tenant(request)
        return Response(services.compliance_dashboard(tenant))


class ComplianceReminderView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "disclosures.view", "POST": "disclosures.assign"}

    def get(self, request):
        tenant = get_current_tenant(request)
        return Response(services.compliance_reminder_report(tenant))

    def post(self, request):
        tenant = get_current_tenant(request)
        dry_run = _parse_bool(request.data.get("dry_run", True))
        return Response(
            services.compliance_reminder_report(
                tenant,
                actor=request.user,
                emit=not dry_run,
                request=request,
            )
        )


class ChecklistReconcileView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "disclosures.view", "POST": "disclosures.edit"}

    def get(self, request):
        tenant = get_current_tenant(request)
        return Response(services.checklist_reconciliation_plan(tenant))

    def post(self, request):
        tenant = get_current_tenant(request)
        dry_run = _parse_bool(request.data.get("dry_run", False))
        return Response(
            services.reconcile_tenant_checklist(
                tenant,
                actor=request.user,
                dry_run=dry_run,
                request=request,
            )
        )


def _parse_bool(value):
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


PUBLIC_DISCLOSURE_DUE_SOON_DAYS = 30


def _public_disclosure_queryset(tenant):
    return (
        TenantDisclosureItem.objects.for_tenant(tenant)
        .filter(
            Q(
                current_version__tenant=tenant,
                current_version__status=TenantDisclosureVersion.Status.PUBLISHED,
            )
            | Q(status=TenantDisclosureItem.Status.NOT_APPLICABLE)
        )
        .select_related(
            "definition__section",
            "definition__section__framework",
            "current_version",
            "assigned_owner_membership__user",
            "assigned_reviewer_membership__user",
            "assignment_updated_by",
        )
        .prefetch_related("current_version__documents__file_asset")
        .order_by("definition__section__sequence", "definition__sequence")
    )


def _public_disclosure_freshness(item):
    """Return public freshness metadata without exposing private workflow state."""
    now = timezone.now()
    due_at = item.next_review_due_at
    if item.status == TenantDisclosureItem.Status.NOT_APPLICABLE:
        status = "not_applicable"
        label = "Not applicable"
        severity = "neutral"
        days_until_due = None
    elif due_at is None:
        status = "unknown"
        label = "Review date unavailable"
        severity = "warning"
        days_until_due = None
    else:
        delta_seconds = (due_at - now).total_seconds()
        days_until_due = int(delta_seconds // 86400)
        if delta_seconds < 0:
            status = "overdue"
            label = "Review overdue"
            severity = "critical"
        elif delta_seconds <= PUBLIC_DISCLOSURE_DUE_SOON_DAYS * 86400:
            status = "due_soon"
            label = "Review due soon"
            severity = "warning"
        else:
            status = "fresh"
            label = "Recently reviewed"
            severity = "ok"

    return {
        "status": status,
        "label": label,
        "severity": severity,
        "last_reviewed_at": item.last_reviewed_at,
        "next_review_due_at": due_at,
        "days_until_due": days_until_due,
        "due_soon_threshold_days": PUBLIC_DISCLOSURE_DUE_SOON_DAYS,
    }


def _public_disclosure_documents(version, tenant):
    if version is None:
        return []
    documents = []
    public_documents = version.documents.select_related("file_asset").filter(
        tenant=tenant,
        file_asset__tenant=tenant,
        file_asset__visibility=FileAsset.Visibility.PUBLIC,
    )
    for document in public_documents:
        public_url = document.file_asset.public_url
        if not public_url:
            continue
        documents.append(
            {
                "label": document.document_label or document.file_asset.original_filename,
                "filename": document.file_asset.original_filename,
                "is_primary": document.is_primary,
                "url": public_url,
            }
        )
    return documents


def _public_disclosure_row(item, tenant):
    definition = item.definition
    section = definition.section
    version = item.current_version
    is_not_applicable = item.status == TenantDisclosureItem.Status.NOT_APPLICABLE
    public_code = definition.code.lower()
    return {
        "code": definition.code,
        "public_code": public_code,
        "section": section.code,
        "section_name": section.name,
        "status": item.status,
        "applicability_status": item.applicability_status,
        "not_applicable_reason": item.not_applicable_reason if is_not_applicable else "",
        "title": (version.title if version and version.title else definition.title),
        "content_body": version.content_body if version else "",
        "structured_data": version.structured_data if version else {},
        "external_links": version.external_links if version else [],
        "documents": _public_disclosure_documents(version, tenant),
        "published_at": version.published_at if version else item.last_reviewed_at,
        "last_reviewed_at": item.last_reviewed_at,
        "next_review_due_at": item.next_review_due_at,
        "freshness": _public_disclosure_freshness(item),
        "anchor_id": public_code,
        "public_url": _tenant_public_url_for_payload(tenant, f"disclosures/{public_code}"),
        "section_url": _tenant_public_url_for_payload(tenant, f"disclosures#{section.code}"),
    }


class PublicDisclosureListView(APIView):
    """Public UGC disclosure page data.

    No login is required. Only formally published disclosure versions and
    disclosure items explicitly marked Not Applicable are exposed. Draft,
    submitted and approved-but-unpublished content remains private.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, tenant_slug):
        tenant = get_public_tenant_or_raise(tenant_slug)
        items = _public_disclosure_queryset(tenant)
        sections = {}
        results = []
        published_count = 0
        not_applicable_count = 0
        stale_count = 0
        due_soon_count = 0

        for item in items:
            definition = item.definition
            section = definition.section
            sections.setdefault(
                section.code,
                {
                    "code": section.code,
                    "name": section.name,
                    "sequence": section.sequence,
                    "items_count": 0,
                },
            )["items_count"] += 1

            is_not_applicable = item.status == TenantDisclosureItem.Status.NOT_APPLICABLE
            if is_not_applicable:
                not_applicable_count += 1
            else:
                published_count += 1

            row = _public_disclosure_row(item, tenant)
            if row["freshness"]["status"] == "overdue":
                stale_count += 1
            elif row["freshness"]["status"] == "due_soon":
                due_soon_count += 1
            results.append(row)

        record_public_analytics_event(
            tenant=tenant,
            event_type=PublicAnalyticsEvent.EventType.DISCLOSURE_VIEW,
            request=request,
            path="/disclosures",
            canonical_url=_tenant_public_url_for_payload(tenant, "disclosures"),
            source_type="disclosure_index",
            title="Disclosures",
            result_count=len(results),
            metadata={"published_items": published_count, "not_applicable_items": not_applicable_count},
        )
        payload = {
            "tenant": {
                "slug": tenant.slug,
                "name": tenant.name,
                "institution_type": tenant.institution_type,
            },
            "summary": {
                "total_public_items": len(results),
                "published_items": published_count,
                "not_applicable_items": not_applicable_count,
                "review_overdue_items": stale_count,
                "review_due_soon_items": due_soon_count,
            },
            "sections": sorted(sections.values(), key=lambda value: value["sequence"]),
            "results": results,
        }
        return public_cache_response(payload)


class PublicDisclosureDetailView(APIView):
    """Stable anonymous permalink payload for one public disclosure item."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, tenant_slug, item_code):
        tenant = get_public_tenant_or_raise(tenant_slug)
        item = get_object_or_404(
            _public_disclosure_queryset(tenant),
            definition__code__iexact=item_code,
        )
        record_public_analytics_event(
            tenant=tenant,
            event_type=PublicAnalyticsEvent.EventType.DISCLOSURE_VIEW,
            request=request,
            path=f"/disclosures/{item.definition.code.lower()}",
            canonical_url=_tenant_public_url_for_payload(tenant, f"disclosures/{item.definition.code.lower()}"),
            source_type="disclosure_item",
            source_id=item.id,
            source_slug=item.definition.code.lower(),
            title=(item.current_version.title if item.current_version and item.current_version.title else item.definition.title),
        )
        payload = {
            "tenant": {
                "slug": tenant.slug,
                "name": tenant.name,
                "institution_type": tenant.institution_type,
            },
            "section": {
                "code": item.definition.section.code,
                "name": item.definition.section.name,
                "sequence": item.definition.section.sequence,
            },
            "item": _public_disclosure_row(item, tenant),
        }
        return public_cache_response(payload)
