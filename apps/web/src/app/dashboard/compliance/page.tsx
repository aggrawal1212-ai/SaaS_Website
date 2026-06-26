import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { ComplianceReviewClient } from "./compliance-review-client";

export default function ComplianceReviewPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Compliance review requires an institution context">
      <ComplianceReviewClient />
    </RouteScopeGuard>
  );
}
