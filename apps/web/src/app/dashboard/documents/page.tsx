import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { DocumentManagementClient } from "./document-management-client";

export default function DocumentsPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Documents require an institution context">
      <DocumentManagementClient />
    </RouteScopeGuard>
  );
}
