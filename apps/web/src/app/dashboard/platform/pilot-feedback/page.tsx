import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { PlatformPilotFeedbackClient } from "./platform-pilot-feedback-client";

export const metadata = {
  title: "Pilot Feedback | HEI SaaS Platform",
};

export default function PlatformPilotFeedbackPage() {
  return (
    <RouteScopeGuard mode="platform" title="Pilot feedback is platform-only">
      <PlatformPilotFeedbackClient />
    </RouteScopeGuard>
  );
}
