import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { PlatformSecurityClient } from "./platform-security-client";

export default function PlatformSecurityPage() {
  return (
    <RouteScopeGuard mode="platform" title="Security and privacy operations are platform-only">
      <PlatformSecurityClient />
    </RouteScopeGuard>
  );
}
