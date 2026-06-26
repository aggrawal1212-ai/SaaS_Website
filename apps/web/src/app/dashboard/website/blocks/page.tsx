import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { ReusableBlocksClient } from "./reusable-blocks-client";

export const dynamic = "force-dynamic";

export const metadata = {
  title: "Reusable Blocks | HEI SaaS",
};

export default function WebsiteReusableBlocksPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Reusable blocks require an institution context">
      <ReusableBlocksClient />
    </RouteScopeGuard>
  );
}
