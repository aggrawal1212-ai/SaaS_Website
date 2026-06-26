import { FutureModuleNotice } from "../../../components/FutureModuleNotice";
import { RouteScopeGuard } from "../../../components/RouteScopeGuard";

export default function PaymentsPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Payments are not enabled in the website-builder scope">
      <FutureModuleNotice
        moduleName="Payments"
        description="Online payment collection is a future ERP/commercial workflow and is not part of the current website-builder completion path."
        websiteAlternative="For the website-builder phase, publish public fee notices, prospectus documents, and external official payment links as normal content."
      />
    </RouteScopeGuard>
  );
}
