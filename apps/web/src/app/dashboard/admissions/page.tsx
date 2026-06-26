import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { AdmissionsInformationClient } from "./admissions-information-client";

export const dynamic = "force-dynamic";

export default function AdmissionsPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Admissions information requires an institution context">
      <AdmissionsInformationClient />
    </RouteScopeGuard>
  );
}
