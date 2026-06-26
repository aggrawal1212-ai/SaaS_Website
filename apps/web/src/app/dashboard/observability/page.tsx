import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { ObservabilityClient } from "./observability-client";

export const metadata = {
  title: "Tenant Health | HEI SaaS Platform",
};

export default function ObservabilityPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Tenant health requires an institution context">
      <ObservabilityClient />
    </RouteScopeGuard>
  );
}
