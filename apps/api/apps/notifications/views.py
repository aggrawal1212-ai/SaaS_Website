from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import generics

from apps.rbac.permissions import HasTenantPermission
from apps.tenants.middleware import get_current_tenant

from .models import Notification
from .serializers import NotificationSerializer
from .services import generate_disclosure_review_reminders, notification_summary


class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [HasTenantPermission]
    required_permission = "notifications.view"

    def get_queryset(self):
        tenant = get_current_tenant(self.request)
        queryset = Notification.objects.for_tenant(tenant).filter(recipient_user=self.request.user)
        status_value = self.request.query_params.get("status")
        category = self.request.query_params.get("category")
        severity = self.request.query_params.get("severity")
        if status_value:
            queryset = queryset.filter(status=status_value)
        if category:
            queryset = queryset.filter(category=category)
        if severity:
            queryset = queryset.filter(severity=severity)
        return queryset.order_by("-created_at")


class NotificationSummaryView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = "notifications.view"

    def get(self, request):
        tenant = get_current_tenant(request)
        return Response(notification_summary(tenant, request.user))


class NotificationMarkReadView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "notifications.update"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        notification = Notification.objects.for_tenant(tenant).filter(
            pk=pk, recipient_user=request.user
        ).first()
        if notification is None:
            return Response({"detail": "Notification not found."}, status=status.HTTP_404_NOT_FOUND)
        notification.status = Notification.Status.READ
        notification.read_at = timezone.now()
        notification.save(update_fields=["status", "read_at", "updated_at"])
        return Response(NotificationSerializer(notification).data)


class NotificationArchiveView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "notifications.update"}

    def post(self, request, pk):
        tenant = get_current_tenant(request)
        notification = Notification.objects.for_tenant(tenant).filter(
            pk=pk, recipient_user=request.user
        ).first()
        if notification is None:
            return Response({"detail": "Notification not found."}, status=status.HTTP_404_NOT_FOUND)
        notification.status = Notification.Status.ARCHIVED
        notification.archived_at = timezone.now()
        notification.save(update_fields=["status", "archived_at", "updated_at"])
        return Response(NotificationSerializer(notification).data)


class NotificationMarkAllReadView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "notifications.update"}

    def post(self, request):
        tenant = get_current_tenant(request)
        now = timezone.now()
        updated = Notification.objects.for_tenant(tenant).filter(
            recipient_user=request.user,
            status=Notification.Status.UNREAD,
        ).update(status=Notification.Status.READ, read_at=now, updated_at=now)
        return Response({"updated": updated})


class GenerateDisclosureReviewReminderView(APIView):
    permission_classes = [HasTenantPermission]
    required_permission = {"POST": "notifications.generate"}

    def post(self, request):
        tenant = get_current_tenant(request)
        window_days = int(request.data.get("window_days", 14) or 14)
        result = generate_disclosure_review_reminders(tenant=tenant, window_days=window_days)
        return Response(result.as_dict(), status=status.HTTP_201_CREATED)
