import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { MasterDataClient } from "./master-data-client";

export default function MasterDataPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Master data requires an institution context">
      <MasterDataClient />
    </RouteScopeGuard>
  );
}
