import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { PublicAnalyticsClient } from "./public-analytics-client";

export default function PublicAnalyticsPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Public analytics requires an institution context">
      <PublicAnalyticsClient />
    </RouteScopeGuard>
  );
}
