import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { NotificationCenterClient } from "./notification-center-client";

export default function NotificationsPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Notifications require an institution context">
      <NotificationCenterClient />
    </RouteScopeGuard>
  );
}
