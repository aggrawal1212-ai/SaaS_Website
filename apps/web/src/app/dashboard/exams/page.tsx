import { FutureModuleNotice } from "../../../components/FutureModuleNotice";
import { RouteScopeGuard } from "../../../components/RouteScopeGuard";

export default function ExamsPage() {
  return (
    <RouteScopeGuard mode="tenant" title="Exam Management is not enabled in the website-builder scope">
      <FutureModuleNotice
        moduleName="Exam Management"
        description="Exam Management is a future ERP module and is not part of the current local website-builder completion path. It is intentionally hidden from normal tenant workflow."
        websiteAlternative="For public examination information, create informational pages and notices with links to timetable, ordinance, result or external examination portals."
      />
    </RouteScopeGuard>
  );
}
