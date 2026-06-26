import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { LaunchCenterClient } from "./launch-center-client";

export default function WebsiteLaunchCenterPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Launch centre requires an institution context">
      <LaunchCenterClient />
    </RouteScopeGuard>
  );
}
