import { RouteScopeGuard } from "../../../../../components/RouteScopeGuard";
import { ImportBatchDetailClient } from "./import-batch-detail-client";

interface MasterDataImportBatchDetailPageProps {
  params: Promise<{ batchId: string }>;
}

export default async function MasterDataImportBatchDetailPage({ params }: MasterDataImportBatchDetailPageProps) {
  const { batchId } = await params;
  return (
    <RouteScopeGuard mode="tenant" title="Import batch details require an institution context">
      <ImportBatchDetailClient batchId={batchId} />
    </RouteScopeGuard>
  );
}
