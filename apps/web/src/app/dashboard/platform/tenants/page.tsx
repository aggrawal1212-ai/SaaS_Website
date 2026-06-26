import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { PlatformTenantOnboardingClient } from "./platform-tenant-onboarding-client";

export default function PlatformTenantOnboardingPage() {
  return (
    <RouteScopeGuard mode="platform" title="Institution onboarding is platform-only">
      <PlatformTenantOnboardingClient />
    </RouteScopeGuard>
  );
}
