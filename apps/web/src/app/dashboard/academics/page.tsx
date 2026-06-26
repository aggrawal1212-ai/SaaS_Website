import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { AcademicMasterClient } from "./academic-master-client";

export default function AcademicMasterPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Academic master requires an institution context">
      <AcademicMasterClient />
    </RouteScopeGuard>
  );
}
