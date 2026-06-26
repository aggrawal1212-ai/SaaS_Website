import { RouteScopeGuard } from "../../../../../components/RouteScopeGuard";
import { HomepageSectionEditorClient } from "./homepage-section-editor-client";

export const dynamic = "force-dynamic";

export default function HomepageSectionEditorPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Homepage section editor requires an institution context">
      <HomepageSectionEditorClient />
    </RouteScopeGuard>
  );
}
