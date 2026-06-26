import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { PlatformPilotWalkthroughClient } from "./platform-pilot-walkthrough-client";

export const metadata = {
  title: "Pilot Walkthrough | HEI SaaS Platform",
};

export default function PlatformPilotWalkthroughPage() {
  return (
    <RouteScopeGuard mode="platform" title="Pilot walkthrough is platform-only">
      <PlatformPilotWalkthroughClient />
    </RouteScopeGuard>
  );
}
