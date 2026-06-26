import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { DisclosuresClient } from "./disclosures-client";

export const metadata = {
  title: "UGC Disclosures | HEI SaaS Platform",
};

export default function DisclosuresPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Disclosures require an institution context">
      <DisclosuresClient />
    </RouteScopeGuard>
  );
}
