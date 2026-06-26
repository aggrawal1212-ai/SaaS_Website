import { DashboardActionDock } from "../../components/DashboardActionDock";

export default function DashboardLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <div className="min-h-screen pb-24">
      <DashboardActionDock />
      {children}
    </div>
  );
}
