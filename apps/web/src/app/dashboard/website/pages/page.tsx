import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { StructuredPagesClient } from "./structured-pages-client";

export const dynamic = "force-dynamic";

export default function WebsiteStructuredPagesPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Website pages require an institution context">
      <StructuredPagesClient />
    </RouteScopeGuard>
  );
}
