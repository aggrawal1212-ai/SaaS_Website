import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { SubAdminAccessClient } from "./sub-admin-access-client";

export const dynamic = "force-dynamic";

export const metadata = {
  title: "Sub-admin access | HEI SaaS",
};

export default function SubAdminAccessPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Sub-admin access requires an institution context">
      <SubAdminAccessClient />
    </RouteScopeGuard>
  );
}
