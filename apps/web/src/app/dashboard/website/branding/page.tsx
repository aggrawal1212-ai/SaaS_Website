import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { BrandingDesignerClient } from "./branding-designer-client";

export const dynamic = "force-dynamic";

export const metadata = {
  title: "Branding designer | HEI SaaS",
};

export default function BrandingDesignerPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Branding requires an institution context">
      <BrandingDesignerClient />
    </RouteScopeGuard>
  );
}
