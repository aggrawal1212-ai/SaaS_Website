import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { WebsiteSetupWizardClient } from "./setup-wizard-client";

export default function WebsiteSetupPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Start Website requires an institution context">
      <WebsiteSetupWizardClient />
    </RouteScopeGuard>
  );
}
