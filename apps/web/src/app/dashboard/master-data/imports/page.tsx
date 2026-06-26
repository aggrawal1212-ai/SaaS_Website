import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { ImportBatchHistoryClient } from "./import-batch-history-client";

export default function MasterDataImportHistoryPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Import history requires an institution context">
      <ImportBatchHistoryClient />
    </RouteScopeGuard>
  );
}
