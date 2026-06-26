"use client";

import Link from "next/link";
import { useEffect, useMemo, useState, type ReactNode } from "react";

import { StatusBadge } from "../../../components/StatusBadge";
import { ApiError } from "../../../lib/api-client";
import {
  fetchAssignedDisclosures,
  fetchComplianceDashboard,
  fetchComplianceFrameworks,
  type AssignedDisclosureQueue,
  type ComplianceDashboard,
  type ComplianceFramework,
  type ComplianceReminderRow,
  type ComplianceReviewItem,
  type ComplianceReviewSection,
} from "../../../lib/compliance-review";

const WORKFLOW_QUEUE_LABELS: Record<string, string> = {
  drafts: "Drafts",
  submitted_for_review: "Submitted for review",
  changes_requested: "Changes requested",
  approved_for_publish: "Approved for public site",
  published_with_pending_revision: "Published with pending revision",
  not_applicable: "Not applicable",
  review_overdue: "Review overdue",
  review_due_soon: "Review due soon",
};

const FRAMEWORK_COPY: Record<string, string> = {
  UGC_PUBLIC_SELF_DISCLOSURE: "Active register. Track every mandatory public self-disclosure item and publish approved evidence.",
  NAAC: "Framework registered for planning visibility; NAAC item design is not enabled yet.",
  NIRF: "Framework registered for planning visibility; formal NIRF metrics and evidence mapping are pending.",
  AISHE: "Framework registered for planning visibility; AISHE-specific form and data requirements need domain review.",
  IQAC: "Framework registered for planning visibility; IQAC workflow and evidence matrix will be added separately.",
};

export function ComplianceReviewClient() {
  const [dashboard, setDashboard] = useState<ComplianceDashboard | null>(null);
  const [frameworks, setFrameworks] = useState<ComplianceFramework[]>([]);
  const [assignedQueue, setAssignedQueue] = useState<AssignedDisclosureQueue | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [dashboardPayload, frameworkPayload, assignedPayload] = await Promise.all([
          fetchComplianceDashboard(),
          fetchComplianceFrameworks(),
          fetchAssignedDisclosures(),
        ]);
        if (!isMounted) return;
        setDashboard(dashboardPayload);
        setFrameworks(frameworkPayload);
        setAssignedQueue(assignedPayload);
      } catch (err) {
        if (!isMounted) return;
        if (err instanceof ApiError) {
          setError(err.message);
          if (err.status === 401) window.location.href = "/auth/login";
        } else {
          setError("Could not load compliance dashboard from the local API.");
        }
      } finally {
        if (isMounted) setLoading(false);
      }
    }
    load();
    return () => {
      isMounted = false;
    };
  }, []);

  const weakestSections = useMemo(() => {
    return [...(dashboard?.sections ?? [])]
      .sort((a, b) => a.compliance_percentage - b.compliance_percentage || a.sequence - b.sequence)
      .slice(0, 5);
  }, [dashboard]);

  if (loading) {
    return <Shell><Panel><p className="text-sm font-medium text-slate-600">Loading compliance dashboard...</p></Panel></Shell>;
  }

  if (error || !dashboard) {
    return (
      <Shell>
        <div className="rounded-3xl border border-red-200 bg-red-50 p-8 text-red-800 shadow-sm">
          <h1 className="text-xl font-semibold">Compliance dashboard could not load</h1>
          <p className="mt-2 text-sm">{error}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-red-700" href="/dashboard">
              Back to dashboard
            </Link>
            <button className="rounded-xl bg-red-700 px-4 py-2 text-sm font-semibold text-white" onClick={() => window.location.reload()}>
              Retry
            </button>
          </div>
        </div>
      </Shell>
    );
  }

  const overdueItems = dashboard.attention.review_calendar.overdue;
  const unassignedMandatory = dashboard.attention.unassigned_mandatory ?? [];
  const reminders = dashboard.reminders;

  return (
    <Shell>
      <header className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Compliance and disclosures</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">{dashboard.tenant.name}</h1>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
              Track active UGC public self-disclosure work, registered compliance frameworks, assigned item queues, and review-date risks. Catalog-only frameworks are visible for planning only and are not counted as completed registers.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard/disclosures">
              Disclosure register
            </Link>
            <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href={`/${dashboard.tenant.slug}/disclosures`}>
              Public disclosures
            </Link>
            <Link className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800" href="/dashboard">
              Dashboard
            </Link>
          </div>
        </div>
      </header>

      <section className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {dashboard.cards.slice(0, 4).map((card) => (
          <DashboardCard key={card.key} label={card.label} value={`${card.value}${card.unit === "%" ? "%" : ""}`} helper={card.unit === "%" ? "Current coverage" : card.unit} severity={card.severity} />
        ))}
      </section>

      <section className="mt-6 grid gap-4 md:grid-cols-3">
        <DashboardCard label="Owner assignments" value={String(dashboard.summary.assigned_owner_items)} helper="Items with a responsible owner" severity={dashboard.summary.assigned_owner_items ? "ok" : "warning"} />
        <DashboardCard label="Reviewer assignments" value={String(dashboard.summary.assigned_reviewer_items)} helper="Items with a named reviewer" severity={dashboard.summary.assigned_reviewer_items ? "ok" : "warning"} />
        <DashboardCard label="Mandatory items without owner" value={String(dashboard.summary.unassigned_mandatory_items)} helper="Needs accountability before pilot" severity={dashboard.summary.unassigned_mandatory_items ? "warning" : "ok"} />
      </section>

      {reminders ? (
        <section className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <DashboardCard label="Owner overdue" value={String(reminders.summary.owner_overdue)} helper="Owner tasks past due" severity={reminders.summary.owner_overdue ? "critical" : "ok"} />
          <DashboardCard label="Reviewer overdue" value={String(reminders.summary.reviewer_overdue)} helper="Review tasks past due" severity={reminders.summary.reviewer_overdue ? "critical" : "ok"} />
          <DashboardCard label="Due soon" value={String(reminders.summary.owner_due_soon + reminders.summary.reviewer_due_soon + reminders.summary.public_review_due_soon)} helper="Reminder window" severity={(reminders.summary.owner_due_soon + reminders.summary.reviewer_due_soon + reminders.summary.public_review_due_soon) ? "warning" : "ok"} />
          <DashboardCard label="Escalations" value={String(reminders.summary.total_escalations)} helper="Audit-only reminder policy" severity={reminders.summary.critical_escalations ? "critical" : reminders.summary.total_escalations ? "warning" : "ok"} />
        </section>
      ) : null}

      {reminders ? <ReminderPolicyPanel reminders={reminders} /> : null}

      <section className="mt-6">
        <div className="mb-3 flex items-center justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold text-slate-950">Compliance framework registry</h2>
            <p className="mt-1 text-sm text-slate-500">Only UGC is active. Other frameworks are registered so they can be enabled deliberately after domain review.</p>
          </div>
        </div>
        <div className="grid gap-4 lg:grid-cols-2 xl:grid-cols-3">
          {frameworks.map((framework) => <FrameworkCard key={framework.id} framework={framework} />)}
        </div>
      </section>

      <section className="mt-6 grid gap-6 xl:grid-cols-[1.05fr_0.95fr]">
        <Panel>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
            <div>
              <h2 className="text-xl font-semibold text-slate-950">My assigned disclosure work</h2>
              <p className="mt-1 text-sm text-slate-500">Owner and reviewer queues are based on your current institution membership.</p>
            </div>
            {assignedQueue?.membership ? <StatusBadge value={assignedQueue.membership.designation || assignedQueue.membership.membership_type} /> : null}
          </div>
          <div className="mt-5 grid gap-4 lg:grid-cols-2">
            <AssignedQueueCard
              title="Items I own"
              count={assignedQueue?.summary.owned_items ?? 0}
              items={assignedQueue?.owned_items ?? []}
              emptyText="No disclosure item is assigned to you as owner."
            />
            <AssignedQueueCard
              title="Items I review"
              count={assignedQueue?.summary.review_items ?? 0}
              items={assignedQueue?.review_items ?? []}
              emptyText="No disclosure item is assigned to you for review."
            />
          </div>
        </Panel>

        <Panel>
          <h2 className="text-xl font-semibold text-slate-950">Recommended actions</h2>
          <p className="mt-1 text-sm text-slate-500">Follow these before launch or compliance publication review.</p>
          <ol className="mt-5 space-y-3">
            {dashboard.attention.recommended_actions.map((action, index) => (
              <li className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm leading-6 text-slate-700" key={action}>
                <span className="mr-2 font-semibold text-slate-950">{index + 1}.</span>{action}
              </li>
            ))}
          </ol>
        </Panel>
      </section>

      <section className="mt-6 grid gap-6 xl:grid-cols-3">
        <AttentionList title="Unassigned mandatory items" items={unassignedMandatory.slice(0, 10)} emptyText="All currently visible mandatory gaps have an owner, or no mandatory gap is open." />
        <AttentionList title="Overdue review items" items={overdueItems.slice(0, 10)} emptyText="No disclosure item is overdue for review." />
        <AttentionList title="Approved but not public" items={dashboard.workflow.queues.approved_for_publish ?? []} emptyText="No approved item is waiting for publication." />
      </section>

      <section className="mt-6 grid gap-6 xl:grid-cols-[1.1fr_0.9fr]">
        <Panel>
          <h2 className="text-xl font-semibold text-slate-950">Weakest UGC sections</h2>
          <p className="mt-1 text-sm text-slate-500">Lowest-coverage sections are shown first so the institution can focus review effort.</p>
          <div className="mt-5 space-y-4">
            {weakestSections.map((section) => (
              <SectionProgress key={section.code} section={section} />
            ))}
          </div>
        </Panel>

        <Panel>
          <h2 className="text-xl font-semibold text-slate-950">Workflow queue totals</h2>
          <div className="mt-5 grid gap-3 sm:grid-cols-2">
            {Object.entries(dashboard.workflow.summary).map(([key, count]) => (
              <div className="rounded-2xl border border-slate-200 p-4" key={key}>
                <p className="text-sm font-semibold text-slate-800">{WORKFLOW_QUEUE_LABELS[key] ?? labelize(key)}</p>
                <p className="mt-2 text-3xl font-bold text-slate-950">{count}</p>
              </div>
            ))}
          </div>
        </Panel>
      </section>

      <section className="mt-6 grid gap-6 xl:grid-cols-[0.95fr_1.05fr]">
        <ReconciliationPanel dashboard={dashboard} />
        <Panel>
          <h2 className="text-xl font-semibold text-slate-950">UGC section coverage</h2>
          <div className="mt-5 overflow-hidden rounded-2xl border border-slate-200">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">Section</th>
                  <th className="px-4 py-3">Total</th>
                  <th className="px-4 py-3">Mandatory</th>
                  <th className="px-4 py-3">Coverage</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {dashboard.sections.map((section) => (
                  <tr key={section.code}>
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-900">{section.name}</p>
                      <p className="text-xs text-slate-500">{section.code}</p>
                    </td>
                    <td className="px-4 py-3 text-slate-600">{section.compliant}/{section.total}</td>
                    <td className="px-4 py-3 text-slate-600">{section.mandatory_compliant}/{section.mandatory_total}</td>
                    <td className="px-4 py-3"><StatusBadge value={`${section.compliance_percentage}%`} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      </section>
    </Shell>
  );
}

function Shell({ children }: { children: ReactNode }) {
  return <main className="mx-auto max-w-7xl px-6 py-8">{children}</main>;
}

function Panel({ children }: { children: ReactNode }) {
  return <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">{children}</div>;
}

function DashboardCard({ label, value, helper, severity }: { label: string; value: string; helper: string; severity: string }) {
  const tone = severity === "critical" ? "border-red-200 bg-red-50" : severity === "warning" ? "border-amber-200 bg-amber-50" : "border-slate-200 bg-white";
  return (
    <div className={`rounded-3xl border p-5 shadow-sm ${tone}`}>
      <p className="text-sm font-medium text-slate-600">{label}</p>
      <p className="mt-3 text-3xl font-bold text-slate-950">{value}</p>
      <p className="mt-1 text-sm text-slate-500">{helper}</p>
    </div>
  );
}

function FrameworkCard({ framework }: { framework: ComplianceFramework }) {
  const enabled = framework.checklist_available;
  const completionPercent = framework.tenant_items_count
    ? Math.round((framework.tenant_compliant_items_count / framework.tenant_items_count) * 100)
    : 0;
  return (
    <article className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-blue-700">{framework.short_name || framework.code}</p>
          <h3 className="mt-1 text-lg font-semibold text-slate-950">{framework.name}</h3>
        </div>
        <StatusBadge value={enabled ? "active" : "registered"} />
      </div>
      <p className="mt-3 text-sm leading-6 text-slate-600">
        {FRAMEWORK_COPY[framework.code] ?? (enabled ? "Register active for this framework." : "Framework registered; item catalog not yet enabled.")}
      </p>
      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <MiniMetric label="Definitions" value={String(framework.item_definitions_count)} />
        <MiniMetric label="Institution items" value={String(framework.tenant_items_count)} />
        <MiniMetric label={enabled ? "Ready" : "Status"} value={enabled ? `${completionPercent}%` : "Planned"} />
      </div>
      {!enabled ? (
        <p className="mt-4 rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-3 text-xs leading-5 text-slate-600">
          This framework is not included in coverage calculation yet. Do not report it as complete until its item catalog is formally added.
        </p>
      ) : null}
    </article>
  );
}

function AssignedQueueCard({ title, count, items, emptyText }: { title: string; count: number; items: ComplianceReviewItem[]; emptyText: string }) {
  return (
    <div className="rounded-2xl border border-slate-200 p-4">
      <div className="flex items-center justify-between gap-3">
        <h3 className="font-semibold text-slate-900">{title}</h3>
        <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700">{count}</span>
      </div>
      <div className="mt-4 space-y-3">
        {items.slice(0, 5).map((item) => <ItemSummary key={`${title}-${item.id}`} item={item} />)}
        {!items.length ? <p className="rounded-xl border border-dashed border-slate-300 p-3 text-sm text-slate-500">{emptyText}</p> : null}
      </div>
    </div>
  );
}

function AttentionList({ title, items, emptyText }: { title: string; items: ComplianceReviewItem[]; emptyText: string }) {
  return (
    <Panel>
      <h2 className="text-xl font-semibold text-slate-950">{title}</h2>
      <div className="mt-5 space-y-3">
        {items.length ? items.map((item) => <ItemSummary key={`${title}-${item.id}`} item={item} showAssignment />) : (
          <p className="rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-slate-500">{emptyText}</p>
        )}
      </div>
    </Panel>
  );
}


function ReminderPolicyPanel({ reminders }: { reminders: NonNullable<ComplianceDashboard["reminders"]> }) {
  const escalationRows = reminders.escalations ?? [];
  return (
    <Panel>
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h2 className="text-xl font-semibold text-slate-950">Reminder and escalation policy</h2>
          <p className="mt-1 text-sm text-slate-500">
            Local-first reminder evaluation is active. It classifies due-soon, overdue and escalation candidates, but email delivery is not enabled yet.
          </p>
        </div>
        <StatusBadge value={reminders.transport === "audit_only" ? "audit only" : reminders.transport} />
      </div>
      <div className="mt-5 grid gap-3 md:grid-cols-4">
        <MiniMetric label="Owner window" value={`${reminders.policy.owner_due_soon_days} days`} />
        <MiniMetric label="Reviewer window" value={`${reminders.policy.reviewer_due_soon_days} days`} />
        <MiniMetric label="Public review" value={`${reminders.policy.public_review_due_soon_days} days`} />
        <MiniMetric label="Email delivery" value={reminders.email_delivery_enabled ? "Enabled" : "Not enabled"} />
      </div>
      <div className="mt-5 grid gap-4 xl:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 p-4">
          <h3 className="font-semibold text-slate-900">Escalation candidates</h3>
          <div className="mt-4 space-y-3">
            {escalationRows.slice(0, 5).map((item) => <ReminderSummary key={`${item.kind}-${item.id}`} item={item} />)}
            {!escalationRows.length ? <p className="rounded-xl border border-dashed border-slate-300 p-3 text-sm text-slate-500">No escalation candidate is open.</p> : null}
          </div>
        </div>
        <div className="rounded-2xl border border-slate-200 p-4">
          <h3 className="font-semibold text-slate-900">Policy notes</h3>
          <ul className="mt-4 space-y-2 text-sm leading-6 text-slate-600">
            {reminders.policy.notes.map((note) => <li key={note}>• {note}</li>)}
          </ul>
        </div>
      </div>
    </Panel>
  );
}

function ReminderSummary({ item }: { item: ComplianceReminderRow }) {
  return (
    <div className="rounded-2xl border border-slate-200 p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <Link className="font-semibold text-slate-900 hover:text-blue-700 hover:underline" href={`/dashboard/disclosures/${item.id}`}>
            {item.code} · {item.title}
          </Link>
          <p className="mt-1 text-sm text-slate-500">{labelize(item.kind)} · {item.reason ?? item.suggested_action ?? "Review assignment"}</p>
          <p className="mt-1 text-xs text-slate-500">
            Recipient: {item.recipient?.label ?? "Master Admin / compliance lead"}
            {typeof item.days_overdue === "number" ? ` · ${item.days_overdue} days overdue` : ""}
          </p>
        </div>
        <StatusBadge value={item.severity ?? item.priority ?? "reminder"} />
      </div>
    </div>
  );
}

function ItemSummary({ item, showAssignment = false }: { item: ComplianceReviewItem; showAssignment?: boolean }) {
  return (
    <div className="rounded-2xl border border-slate-200 p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <Link className="font-semibold text-slate-900 hover:text-blue-700 hover:underline" href={`/dashboard/disclosures/${item.id}`}>
            {item.code} · {item.title}
          </Link>
          <p className="mt-1 text-sm text-slate-500">{item.section_name} · Expected: {labelize(item.expected_content_type)}</p>
          {item.owner_due_at || item.review_due_at ? (
            <p className="mt-1 text-xs text-slate-500">
              {item.owner_due_at ? `Owner due: ${formatDate(item.owner_due_at)}` : ""}
              {item.owner_due_at && item.review_due_at ? " · " : ""}
              {item.review_due_at ? `Review due: ${formatDate(item.review_due_at)}` : ""}
            </p>
          ) : null}
          {showAssignment ? (
            <p className="mt-2 text-xs text-slate-500">
              Owner: {item.assigned_owner?.label ?? "Not assigned"} · Reviewer: {item.assigned_reviewer?.label ?? "Not assigned"}
            </p>
          ) : null}
        </div>
        <StatusBadge value={item.status} />
      </div>
    </div>
  );
}

function ReconciliationPanel({ dashboard }: { dashboard: ComplianceDashboard }) {
  const issues = [
    ...dashboard.reconciliation.missing_section_codes.map((code) => `Missing section: ${code}`),
    ...dashboard.reconciliation.missing_item_definition_codes.map((code) => `Missing item definition: ${code}`),
    ...dashboard.reconciliation.tenant_missing_item_codes.map((code) => `Institution item missing: ${code}`),
  ];

  return (
    <Panel>
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h2 className="text-xl font-semibold text-slate-950">Disclosure item reconciliation</h2>
          <p className="mt-1 text-sm text-slate-500">This panel is read-only. Repairs remain an explicit administrator action.</p>
        </div>
        <StatusBadge value={dashboard.reconciliation.is_catalog_complete && dashboard.reconciliation.is_tenant_checklist_complete ? "complete" : "incomplete"} />
      </div>
      <div className="mt-5 grid gap-3 sm:grid-cols-3">
        <MiniMetric label="Missing rows" value={String(dashboard.reconciliation.missing_items_count)} />
        <MiniMetric label="Catalog" value={dashboard.reconciliation.is_catalog_complete ? "Complete" : "Needs review"} />
        <MiniMetric label="Items" value={dashboard.reconciliation.is_tenant_checklist_complete ? "Complete" : "Repair needed"} />
      </div>
      {issues.length ? (
        <ul className="mt-5 space-y-2 text-sm text-red-700">
          {issues.slice(0, 12).map((issue) => <li key={issue}>• {issue}</li>)}
        </ul>
      ) : (
        <p className="mt-5 rounded-2xl border border-green-200 bg-green-50 p-4 text-sm text-green-800">UGC catalog and institution item register are complete against the current active matrix.</p>
      )}
    </Panel>
  );
}

function SectionProgress({ section }: { section: ComplianceReviewSection }) {
  return (
    <div className="rounded-2xl border border-slate-200 p-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="font-semibold text-slate-900">{section.name}</p>
          <p className="mt-1 text-sm text-slate-500">
            {section.compliant}/{section.total} ready · {section.attention_required} need action
          </p>
        </div>
        <StatusBadge value={`${section.compliance_percentage}%`} />
      </div>
      <div className="mt-3 h-2 rounded-full bg-slate-100">
        <div className="h-2 rounded-full bg-blue-700" style={{ width: `${Math.min(section.compliance_percentage, 100)}%` }} />
      </div>
    </div>
  );
}

function MiniMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-slate-200 p-3">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-2 text-lg font-bold text-slate-950">{value}</p>
    </div>
  );
}

function formatDate(value: string): string {
  return new Date(value).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

function labelize(value: string): string {
  return value.replaceAll("_", " ");
}
