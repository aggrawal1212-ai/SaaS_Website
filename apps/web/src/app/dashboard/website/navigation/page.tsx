import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { NavigationFooterClient } from "./navigation-footer-client";

export const dynamic = "force-dynamic";

export const metadata = {
  title: "Navigation, Footer & Quick Links | HEI SaaS",
};

export default function NavigationFooterPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Navigation and footer require an institution context">
      <NavigationFooterClient />
    </RouteScopeGuard>
  );
}
