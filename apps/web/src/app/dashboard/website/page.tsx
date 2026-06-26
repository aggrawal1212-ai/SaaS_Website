import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { WebsiteBuilderClient } from "./website-builder-client";

export const dynamic = "force-dynamic";

export const metadata = {
  title: "Website Builder | HEI SaaS",
};

export default function WebsiteBuilderPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Website Builder requires an institution context">
      <WebsiteBuilderClient />
    </RouteScopeGuard>
  );
}
