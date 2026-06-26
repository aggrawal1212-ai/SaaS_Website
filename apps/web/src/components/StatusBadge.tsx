interface StatusBadgeProps {
  value?: string | boolean | null;
  status?: string | boolean | null;
}

const statusLabels: Record<string, string> = {
  not_started: "Not started",
  draft: "Draft",
  under_review: "Under review",
  changes_requested: "Changes requested",
  approved: "Approved",
  published: "Published",
  submitted: "Submitted",
  not_applicable: "Not applicable",
  applicable: "Applicable",
  pending_decision: "Pending decision",
  expired: "Expired",
  archived: "Archived",
  active: "Active",
  inactive: "Inactive",
};

export function StatusBadge({ value, status }: StatusBadgeProps) {
  const resolvedValue = value ?? status;
  const raw = typeof resolvedValue === "boolean" ? (resolvedValue ? "active" : "inactive") : String(resolvedValue ?? "unknown");
  const label = statusLabels[raw] ?? raw.replaceAll("_", " ");
  return (
    <span className="inline-flex rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium capitalize text-slate-700">
      {label}
    </span>
  );
}
