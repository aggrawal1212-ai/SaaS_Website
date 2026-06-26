import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { UserRoleManagementClient } from "./user-role-management-client";

export const dynamic = "force-dynamic";

export const metadata = {
  title: "Users and roles | HEI SaaS",
};

export default function UsersPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Users and roles require an institution context">
      <UserRoleManagementClient />
    </RouteScopeGuard>
  );
}
