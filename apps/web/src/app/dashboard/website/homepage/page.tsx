import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { HomepagePreviewClient } from "./homepage-preview-client";

export const dynamic = "force-dynamic";

export const metadata = {
  title: "Homepage Preview | HEI SaaS",
};

export default function HomepagePreviewPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Homepage preview requires an institution context">
      <HomepagePreviewClient />
    </RouteScopeGuard>
  );
}
