import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { PlatformPilotReadinessClient } from "./platform-pilot-readiness-client";

export default function PlatformPilotReadinessPage() {
  return (
    <RouteScopeGuard mode="platform" title="Pilot readiness is platform-only">
      <PlatformPilotReadinessClient />
    </RouteScopeGuard>
  );
}
