import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { WelcomeClient } from "./welcome-client";

export default function WelcomePage() {
  return (
    <RouteScopeGuard mode="tenant" title="First-login welcome requires an institution context">
      <WelcomeClient />
    </RouteScopeGuard>
  );
}
