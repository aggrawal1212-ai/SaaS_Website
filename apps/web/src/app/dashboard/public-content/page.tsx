import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { PublicContentClient } from "./public-content-client";

export default function PublicContentPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Public content requires an institution context">
      <PublicContentClient />
    </RouteScopeGuard>
  );
}
