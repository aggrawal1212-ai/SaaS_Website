import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { AcademicFeatureLibraryClient } from "./academic-feature-library-client";

export default function AcademicFeatureLibraryPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Website feature library requires an institution context">
      <AcademicFeatureLibraryClient />
    </RouteScopeGuard>
  );
}
