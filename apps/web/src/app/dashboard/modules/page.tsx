import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { ModuleConfigurationClient } from "./module-configuration-client";

export const dynamic = "force-dynamic";

export const metadata = {
  title: "Modules | HEI SaaS",
};

export default function ModulesPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Module configuration requires an institution context">
      <ModuleConfigurationClient />
    </RouteScopeGuard>
  );
}
