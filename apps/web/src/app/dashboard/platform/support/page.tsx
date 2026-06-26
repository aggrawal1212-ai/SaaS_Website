import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { PlatformSupportClient } from "./platform-support-client";

export default function PlatformSupportPage() {
  return (
    <RouteScopeGuard mode="platform" title="Support operations are platform-only">
      <PlatformSupportClient />
    </RouteScopeGuard>
  );
}
