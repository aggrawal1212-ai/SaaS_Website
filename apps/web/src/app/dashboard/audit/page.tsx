import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { AuditActivityClient } from "./audit-activity-client";

export default function AuditActivityPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Activity log requires an institution context">
      <AuditActivityClient />
    </RouteScopeGuard>
  );
}
