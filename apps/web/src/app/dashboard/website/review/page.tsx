import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { WebsiteReviewClient } from "./website-review-client";

export const dynamic = "force-dynamic";

export const metadata = {
  title: "Website Review Queue | HEI SaaS",
};

export default function WebsiteReviewPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Website review requires an institution context">
      <WebsiteReviewClient />
    </RouteScopeGuard>
  );
}
