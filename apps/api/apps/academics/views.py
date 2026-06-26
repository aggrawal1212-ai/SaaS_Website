from rest_framework.exceptions import PermissionDenied

from apps.accounts.subadmin_access import (
    department_scope_ids_for_subadmin,
    filter_departments_for_subadmin,
    filter_programs_for_subadmin,
)
from apps.core.views import TenantDetailView, TenantListCreateView
from apps.tenants.middleware import get_current_tenant

from .models import AcademicCalendar, Department, FeeStructure, MasterDataColumn, MasterDataImportBatch, Program
from .serializers import (
    AcademicCalendarSerializer,
    DepartmentSerializer,
    FeeStructureSerializer,
    MasterDataColumnSerializer,
    MasterDataImportBatchSerializer,
    ProgramSerializer,
)

_DEPT = "academics.manage_departments"
_PROG = "academics.manage_programs"
_CAL = "academics.manage_calendar"


def _assigned_department_ids_or_none(request):
    return department_scope_ids_for_subadmin(request.user, get_current_tenant(request))


def _require_unrestricted_department_scope(request):
    assigned_ids = _assigned_department_ids_or_none(request)
    if assigned_ids is not None:
        raise PermissionDenied("Assigned department users cannot create new departments.")


def _require_assigned_department(request, department_id):
    assigned_ids = _assigned_department_ids_or_none(request)
    if assigned_ids is None:
        return
    if not department_id or department_id not in assigned_ids:
        raise PermissionDenied("You can manage records only for your assigned departments.")


class DepartmentListCreateView(TenantListCreateView):
    model = Department
    serializer_class = DepartmentSerializer
    required_permission = {"POST": _DEPT}
    ordering = "name"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = Department.objects.for_tenant(tenant).order_by("name")
        return filter_departments_for_subadmin(self.request.user, tenant, queryset)

    def perform_create(self, serializer):
        _require_unrestricted_department_scope(self.request)
        super().perform_create(serializer)


class DepartmentDetailView(TenantDetailView):
    model = Department
    serializer_class = DepartmentSerializer
    required_permission = {"PATCH": _DEPT, "PUT": _DEPT, "DELETE": _DEPT}

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = Department.objects.for_tenant(tenant).order_by("name")
        return filter_departments_for_subadmin(self.request.user, tenant, queryset)


class ProgramListCreateView(TenantListCreateView):
    model = Program
    serializer_class = ProgramSerializer
    required_permission = {"POST": _PROG}
    ordering = "name"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = Program.objects.for_tenant(tenant).select_related("department").order_by("name")
        return filter_programs_for_subadmin(self.request.user, tenant, queryset)

    def perform_create(self, serializer):
        department = serializer.validated_data.get("department")
        _require_assigned_department(self.request, department.id if department else None)
        super().perform_create(serializer)


class ProgramDetailView(TenantDetailView):
    model = Program
    serializer_class = ProgramSerializer
    required_permission = {"PATCH": _PROG, "PUT": _PROG, "DELETE": _PROG}

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = Program.objects.for_tenant(tenant).select_related("department").order_by("name")
        return filter_programs_for_subadmin(self.request.user, tenant, queryset)

    def perform_update(self, serializer):
        department = serializer.validated_data.get("department", getattr(serializer.instance, "department", None))
        _require_assigned_department(self.request, department.id if department else None)
        super().perform_update(serializer)


class AcademicCalendarListCreateView(TenantListCreateView):
    model = AcademicCalendar
    serializer_class = AcademicCalendarSerializer
    required_permission = {"POST": _CAL}
    ordering = "-academic_year"


class AcademicCalendarDetailView(TenantDetailView):
    model = AcademicCalendar
    serializer_class = AcademicCalendarSerializer
    required_permission = {"PATCH": _CAL, "PUT": _CAL, "DELETE": _CAL}


class FeeStructureListCreateView(TenantListCreateView):
    model = FeeStructure
    serializer_class = FeeStructureSerializer
    required_permission = {"POST": _PROG}
    ordering = "-academic_year"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = FeeStructure.objects.for_tenant(tenant).select_related("program", "program__department").order_by("-academic_year")
        department_ids = _assigned_department_ids_or_none(self.request)
        if department_ids is None:
            return queryset
        if not department_ids:
            return queryset.none()
        return queryset.filter(program__department_id__in=department_ids)

    def perform_create(self, serializer):
        program = serializer.validated_data.get("program")
        _require_assigned_department(self.request, program.department_id if program else None)
        super().perform_create(serializer)


class FeeStructureDetailView(TenantDetailView):
    model = FeeStructure
    serializer_class = FeeStructureSerializer
    required_permission = {"PATCH": _PROG, "PUT": _PROG, "DELETE": _PROG}

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = FeeStructure.objects.for_tenant(tenant).select_related("program", "program__department").order_by("-academic_year")
        department_ids = _assigned_department_ids_or_none(self.request)
        if department_ids is None:
            return queryset
        if not department_ids:
            return queryset.none()
        return queryset.filter(program__department_id__in=department_ids)

    def perform_update(self, serializer):
        program = serializer.validated_data.get("program", getattr(serializer.instance, "program", None))
        _require_assigned_department(self.request, program.department_id if program else None)
        super().perform_update(serializer)

from math import ceil

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.rbac.permissions import HasTenantPermission
from apps.tenants.middleware import get_current_tenant

from .import_lifecycle import batch_error_report_payload, rollback_master_data_import_batch
from .import_retention import delete_preview_import_batch
from .master_data import (
    export_master_data_xlsx,
    import_master_data_file,
    master_data_schema_payload,
    master_data_template_payload,
    preview_master_data_file,
    reset_master_data_columns,
    sample_csv_text,
    sample_xlsx_bytes,
)


class MasterDataTemplateView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "academics.manage_departments"}

    def get(self, request):
        extra_columns = request.query_params.get("extra_columns", "")
        columns = [item.strip() for item in extra_columns.split(",") if item.strip()]
        return Response(master_data_template_payload(columns, tenant=get_current_tenant(request)))


class MasterDataSampleCsvView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "academics.manage_departments"}

    def get(self, request):
        extra_columns = request.query_params.get("extra_columns", "")
        columns = [item.strip() for item in extra_columns.split(",") if item.strip()]
        response = HttpResponse(sample_csv_text(columns, tenant=get_current_tenant(request)), content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="university-master-data-sample.csv"'
        return response




class MasterDataSampleXlsxView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "academics.manage_departments"}

    def get(self, request):
        extra_columns = request.query_params.get("extra_columns", "")
        columns = [item.strip() for item in extra_columns.split(",") if item.strip()]
        response = HttpResponse(
            sample_xlsx_bytes(columns, tenant=get_current_tenant(request)),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="university-master-data-sample.xlsx"'
        return response


class MasterDataExportXlsxView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "academics.manage_departments"}

    def get(self, request):
        response = HttpResponse(
            export_master_data_xlsx(get_current_tenant(request)),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="university-master-data-export.xlsx"'
        return response


class MasterDataImportSerializer(serializers.Serializer):
    file = serializers.FileField()
    generate_pages = serializers.BooleanField(default=True, required=False)
    publish_pages = serializers.BooleanField(default=False, required=False)

    def validate_file(self, file):
        name = getattr(file, "name", "").lower()
        if not name.endswith((".csv", ".xlsx")):
            raise serializers.ValidationError("Upload a CSV or Excel .xlsx file.")
        return file


class MasterDataPreviewView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "academics.manage_departments"}
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = MasterDataImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = preview_master_data_file(
            get_current_tenant(request),
            serializer.validated_data["file"],
            generate_pages=serializer.validated_data.get("generate_pages", True),
            actor=request.user,
        )
        return Response(result.as_dict(), status=status.HTTP_200_OK)


class MasterDataImportView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "academics.manage_departments"}
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = MasterDataImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = import_master_data_file(
            get_current_tenant(request),
            serializer.validated_data["file"],
            generate_pages=serializer.validated_data.get("generate_pages", True),
            publish_pages=serializer.validated_data.get("publish_pages", False),
            actor=request.user,
        )
        return Response(result.as_dict(), status=status.HTTP_200_OK)



class MasterDataSchemaView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "academics.manage_departments"}

    def get(self, request):
        return Response(master_data_schema_payload(get_current_tenant(request)))


class MasterDataColumnListCreateView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "academics.manage_departments", "POST": "academics.manage_departments"}

    def get(self, request):
        tenant = get_current_tenant(request)
        columns = MasterDataColumn.objects.for_tenant(tenant).order_by("sequence", "label")
        return Response(MasterDataColumnSerializer(columns, many=True).data)

    def post(self, request):
        serializer = MasterDataColumnSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant=get_current_tenant(request), is_system=False)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class MasterDataColumnDetailView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"PATCH": "academics.manage_departments", "PUT": "academics.manage_departments", "DELETE": "academics.manage_departments"}

    def _get_object(self, request, pk):
        return get_object_or_404(MasterDataColumn.objects.for_tenant(get_current_tenant(request)), pk=pk)

    def patch(self, request, pk):
        column = self._get_object(request, pk)
        serializer = MasterDataColumnSerializer(column, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        if column.is_system:
            protected = {"column_key", "canonical_field", "target_entity", "data_type", "is_required"}
            if protected.intersection(serializer.validated_data.keys()):
                return Response({"detail": "System columns can be renamed, reordered, or disabled, but their mapping cannot be changed."}, status=status.HTTP_400_BAD_REQUEST)
        serializer.save()
        return Response(serializer.data)

    def put(self, request, pk):
        return self.patch(request, pk)

    def delete(self, request, pk):
        column = self._get_object(request, pk)
        if column.is_system:
            column.is_active = False
            column.save(update_fields=["is_active", "updated_at"])
            return Response({"detail": "System column disabled. It can be enabled again from the column list."})
        column.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MasterDataSchemaResetView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "academics.manage_departments"}

    def post(self, request):
        reset_master_data_columns(get_current_tenant(request))
        return Response(master_data_schema_payload(get_current_tenant(request)))



def _truthy(value) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "y", "on"}


def _bounded_int(value, *, default: int, minimum: int, maximum: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, parsed))


def _filter_import_batch_queryset(queryset, params):
    mode = str(params.get("mode") or "").strip().lower()
    if mode in {choice for choice, _label in MasterDataImportBatch.Mode.choices}:
        queryset = queryset.filter(mode=mode)

    source_format = str(params.get("source_format") or "").strip().lower()
    if source_format in {choice for choice, _label in MasterDataImportBatch.SourceFormat.choices}:
        queryset = queryset.filter(source_format=source_format)

    status_value = str(params.get("status") or "").strip().lower()
    if status_value in {choice for choice, _label in MasterDataImportBatch.Status.choices}:
        queryset = queryset.filter(status=status_value)

    date_from = parse_date(str(params.get("date_from") or ""))
    if date_from:
        queryset = queryset.filter(created_at__date__gte=date_from)

    date_to = parse_date(str(params.get("date_to") or ""))
    if date_to:
        queryset = queryset.filter(created_at__date__lte=date_to)

    if _truthy(params.get("has_errors")) or _truthy(params.get("only_with_errors")):
        queryset = queryset.exclude(validation_errors=[])

    return queryset

class MasterDataImportBatchListView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "academics.manage_departments"}

    def get(self, request):
        queryset = MasterDataImportBatch.objects.for_tenant(get_current_tenant(request)).select_related("actor").order_by("-created_at")
        queryset = _filter_import_batch_queryset(queryset, request.query_params)

        if _truthy(request.query_params.get("paginated")):
            page_size = _bounded_int(request.query_params.get("page_size"), default=20, minimum=1, maximum=100)
            page = _bounded_int(request.query_params.get("page"), default=1, minimum=1, maximum=100000)
            count = queryset.count()
            start = (page - 1) * page_size
            end = start + page_size
            results = MasterDataImportBatchSerializer(queryset[start:end], many=True).data
            return Response({
                "count": count,
                "page": page,
                "page_size": page_size,
                "total_pages": ceil(count / page_size) if count else 0,
                "results": results,
            })

        return Response(MasterDataImportBatchSerializer(queryset[:50], many=True).data)


class MasterDataImportBatchDetailView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "academics.manage_departments", "DELETE": "academics.manage_departments"}

    def get(self, request, pk):
        batch = get_object_or_404(
            MasterDataImportBatch.objects.for_tenant(get_current_tenant(request)).select_related("actor"),
            pk=pk,
        )
        return Response(MasterDataImportBatchSerializer(batch).data)

    def delete(self, request, pk):
        batch = get_object_or_404(
            MasterDataImportBatch.objects.for_tenant(get_current_tenant(request)).select_related("actor"),
            pk=pk,
        )
        try:
            payload = delete_preview_import_batch(get_current_tenant(request), batch, actor=request.user)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(payload, status=status.HTTP_200_OK)


class MasterDataImportBatchErrorReportView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"GET": "academics.manage_departments"}

    def get(self, request, pk):
        batch = get_object_or_404(
            MasterDataImportBatch.objects.for_tenant(get_current_tenant(request)).select_related("actor"),
            pk=pk,
        )
        response = Response(batch_error_report_payload(batch), status=status.HTTP_200_OK)
        response["Content-Disposition"] = f'attachment; filename="master-data-import-{batch.id}-error-report.json"'
        return response


class MasterDataImportBatchRollbackView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "academics.manage_departments"}

    def post(self, request, pk):
        batch = get_object_or_404(
            MasterDataImportBatch.objects.for_tenant(get_current_tenant(request)).select_related("actor"),
            pk=pk,
        )
        result = rollback_master_data_import_batch(get_current_tenant(request), batch, actor=request.user)
        return Response(result, status=status.HTTP_200_OK)
