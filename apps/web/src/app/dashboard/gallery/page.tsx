import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { GalleryManagementClient } from "./gallery-management-client";

export const dynamic = "force-dynamic";

export default function GalleryManagementPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Gallery requires an institution context">
      <GalleryManagementClient />
    </RouteScopeGuard>
  );
}
