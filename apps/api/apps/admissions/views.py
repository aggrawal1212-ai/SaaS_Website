from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.views import TenantDetailView, TenantListCreateView
from apps.modules.permissions import RequiresModule
from apps.rbac.permissions import HasTenantPermission
from apps.tenants.middleware import get_current_tenant

from .models import (
    AdmissionProgramOffering,
    AdmissionSession,
    Application,
    ApplicationForm,
    ApplicationFormField,
    FeeHead,
)
from .serializers import (
    AdmissionSessionSerializer,
    ApplicationFormFieldSerializer,
    ApplicationFormSerializer,
    ApplicationSerializer,
    FeeHeadSerializer,
    OfferingSerializer,
)
from .services import admissions_readiness_summary

_SESSIONS = "admissions.manage_sessions"
_APPS = "admissions.manage_applications"


class _AdmissionsView:
    permission_classes = [HasTenantPermission, RequiresModule]
    module_code = "ADMISSIONS"


class AdmissionsSummaryView(_AdmissionsView, APIView):
    required_permission = {"GET": _SESSIONS}

    def get(self, request):
        return Response(admissions_readiness_summary(get_current_tenant(request)))


class SessionListCreateView(_AdmissionsView, TenantListCreateView):
    model = AdmissionSession
    serializer_class = AdmissionSessionSerializer
    required_permission = {"GET": _SESSIONS, "POST": _SESSIONS}

    def get_queryset(self):
        return super().get_queryset().annotate(
            application_count=Count("applications", distinct=True),
            offering_count=Count("offerings", distinct=True),
        )


class SessionDetailView(_AdmissionsView, TenantDetailView):
    model = AdmissionSession
    serializer_class = AdmissionSessionSerializer
    required_permission = {"GET": _SESSIONS, "PATCH": _SESSIONS, "PUT": _SESSIONS, "DELETE": _SESSIONS}


class OfferingListCreateView(_AdmissionsView, TenantListCreateView):
    model = AdmissionProgramOffering
    serializer_class = OfferingSerializer
    required_permission = {"GET": _SESSIONS, "POST": _SESSIONS}

    def get_queryset(self):
        return super().get_queryset().select_related("session", "program")


class OfferingDetailView(_AdmissionsView, TenantDetailView):
    model = AdmissionProgramOffering
    serializer_class = OfferingSerializer
    required_permission = {"GET": _SESSIONS, "PATCH": _SESSIONS, "PUT": _SESSIONS, "DELETE": _SESSIONS}


class FormListCreateView(_AdmissionsView, TenantListCreateView):
    model = ApplicationForm
    serializer_class = ApplicationFormSerializer
    required_permission = {"GET": _SESSIONS, "POST": _SESSIONS}

    def get_queryset(self):
        return super().get_queryset().select_related("session").annotate(field_count=Count("fields", distinct=True))


class FormDetailView(_AdmissionsView, TenantDetailView):
    model = ApplicationForm
    serializer_class = ApplicationFormSerializer
    required_permission = {"GET": _SESSIONS, "PATCH": _SESSIONS, "PUT": _SESSIONS, "DELETE": _SESSIONS}


class FormFieldListCreateView(_AdmissionsView, TenantListCreateView):
    model = ApplicationFormField
    serializer_class = ApplicationFormFieldSerializer
    required_permission = {"GET": _SESSIONS, "POST": _SESSIONS}
    ordering = "sequence"

    def get_queryset(self):
        queryset = super().get_queryset().select_related("form")
        form_id = self.request.query_params.get("form")
        if form_id:
            queryset = queryset.filter(form_id=form_id)
        return queryset


class FormFieldDetailView(_AdmissionsView, TenantDetailView):
    model = ApplicationFormField
    serializer_class = ApplicationFormFieldSerializer
    required_permission = {"GET": _SESSIONS, "PATCH": _SESSIONS, "PUT": _SESSIONS, "DELETE": _SESSIONS}


class FeeHeadListCreateView(_AdmissionsView, TenantListCreateView):
    model = FeeHead
    serializer_class = FeeHeadSerializer
    required_permission = {"GET": _SESSIONS, "POST": _SESSIONS}
    ordering = "code"


class FeeHeadDetailView(_AdmissionsView, TenantDetailView):
    model = FeeHead
    serializer_class = FeeHeadSerializer
    required_permission = {"GET": _SESSIONS, "PATCH": _SESSIONS, "PUT": _SESSIONS, "DELETE": _SESSIONS}


class ApplicationListView(_AdmissionsView, TenantListCreateView):
    model = Application
    serializer_class = ApplicationSerializer
    required_permission = {"GET": _APPS, "POST": _APPS}

    def get_queryset(self):
        queryset = super().get_queryset().select_related("session", "program", "applicant_user")
        session_id = self.request.query_params.get("session")
        status_value = self.request.query_params.get("status")
        if session_id:
            queryset = queryset.filter(session_id=session_id)
        if status_value:
            queryset = queryset.filter(status=status_value)
        return queryset


class ApplicationDetailView(_AdmissionsView, TenantDetailView):
    model = Application
    serializer_class = ApplicationSerializer
    required_permission = {"GET": _APPS, "PATCH": _APPS, "PUT": _APPS, "DELETE": _APPS}


class ApplicationSubmitView(_AdmissionsView, APIView):
    required_permission = {"POST": _APPS}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        application = get_object_or_404(Application.objects.for_tenant(tenant), pk=pk)
        if application.status != Application.Status.DRAFT:
            return Response({"detail": "Only draft applications can be submitted."}, status=status.HTTP_400_BAD_REQUEST)
        application.status = Application.Status.SUBMITTED
        application.submitted_at = timezone.now()
        application.save(update_fields=["status", "submitted_at", "updated_at"])
        return Response(ApplicationSerializer(application, context={"request": request}).data)


class ApplicationFeeOrderView(APIView):
    """POST creates a payment order for an application fee via the payment
    abstraction layer. Admissions never talks to payment gateway SDKs directly.
    """

    permission_classes = [HasTenantPermission, RequiresModule]
    module_code = "ADMISSIONS"
    required_permission = {"POST": _APPS}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        application = get_object_or_404(Application.objects.for_tenant(tenant), pk=pk)
        fee_head = get_object_or_404(
            FeeHead.objects.for_tenant(tenant),
            pk=request.data.get("fee_head_id"),
            is_active=True,
        )
        from apps.payments.services import create_payment_order

        order, checkout = create_payment_order(
            tenant,
            source_module="admissions",
            source_object_id=application.id,
            amount_paise=fee_head.amount_paise,
            user=request.user,
            gateway_code=request.data.get("gateway_code"),
        )
        application.status = Application.Status.FEE_PENDING
        application.save(update_fields=["status", "updated_at"])
        return Response({"order_id": str(order.id), "order_status": order.status, **checkout}, status=201)
