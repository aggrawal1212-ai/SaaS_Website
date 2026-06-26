import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { PlatformBillingClient } from "./platform-billing-client";

export default function PlatformBillingPage() {
  return (
    <RouteScopeGuard mode="platform" title="Billing operations are platform-only">
      <PlatformBillingClient />
    </RouteScopeGuard>
  );
}
