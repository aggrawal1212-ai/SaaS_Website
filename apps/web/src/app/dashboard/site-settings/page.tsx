import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { SiteSettingsClient } from "./site-settings-client";

export const dynamic = "force-dynamic";

export const metadata = {
  title: "Site settings | HEI SaaS",
};

export default function SiteSettingsPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Site settings require an institution context">
      <SiteSettingsClient />
    </RouteScopeGuard>
  );
}
