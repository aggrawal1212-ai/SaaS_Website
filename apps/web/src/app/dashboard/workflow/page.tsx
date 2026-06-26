import { RouteScopeGuard } from "../../../components/RouteScopeGuard";
import { WorkflowQueueClient } from "./workflow-queue-client";

export default function WorkflowQueuePage() {
  return (
    <RouteScopeGuard mode="tenant" title="Approval queue requires an institution context">
      <WorkflowQueueClient />
    </RouteScopeGuard>
  );
}
