"use client";

import Link from "next/link";
import { FormEvent, type ReactNode, useEffect, useMemo, useState } from "react";
import { StatusBadge } from "../../../../components/StatusBadge";
import { ApiError } from "../../../../lib/api-client";
import {
  assignTenantSubscription,
  createSubscriptionInvoice,
  fetchPlatformBillingOverview,
  fetchPlatformTenantBilling,
  fetchSubscriptionPlans,
  formatPaise,
  seedDefaultSubscriptionPlans,
  upsertPlanLimitOverride,
  type PlatformBillingOverview,
  type SubscriptionPlanItem,
  type TenantBillingOverview,
} from "../../../../lib/billing-admin";
import { formatBytes } from "../../../../lib/observability-admin";

export function PlatformBillingClient() {
  const [overview, setOverview] = useState<PlatformBillingOverview | null>(null);
  const [plans, setPlans] = useState<SubscriptionPlanItem[]>([]);
  const [selectedSlug, setSelectedSlug] = useState("");
  const [detail, setDetail] = useState<TenantBillingOverview | null>(null);
  const [planCode, setPlanCode] = useState("starter");
  const [invoiceAmount, setInvoiceAmount] = useState("0");
  const [invoiceNumber, setInvoiceNumber] = useState("");
  const [overrideKey, setOverrideKey] = useState("custom_domains");
  const [overrideValue, setOverrideValue] = useState("1");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  async function loadOverview() {
    setLoading(true);
    setError(null);
    try {
      const [billing, planRows] = await Promise.all([fetchPlatformBillingOverview(100), fetchSubscriptionPlans(false)]);
      setOverview(billing);
      setPlans(planRows);
      setPlanCode((current) => current || planRows[0]?.code || "starter");
      setSelectedSlug((current) => current || billing.tenants[0]?.tenant.slug || "");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load billing overview.");
    } finally {
      setLoading(false);
    }
  }

  async function loadDetail(slug: string) {
    if (!slug) return;
    try {
      setDetail(await fetchPlatformTenantBilling(slug));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load institution billing detail.");
    }
  }

  useEffect(() => {
    loadOverview();
  }, []);

  useEffect(() => {
    loadDetail(selectedSlug);
  }, [selectedSlug]);

  const selectedSummary = useMemo(() => overview?.tenants.find((item) => item.tenant.slug === selectedSlug) ?? null, [overview, selectedSlug]);
  const selected = detail ?? selectedSummary;

  async function seedPlans() {
    setSaving(true);
    setError(null);
    try {
      const payload = await seedDefaultSubscriptionPlans();
      setPlans(payload.results);
      setMessage(`Default plans seeded or updated: ${payload.created_or_updated}.`);
      await loadOverview();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not seed default plans.");
    } finally {
      setSaving(false);
    }
  }

  async function submitSubscription(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedSlug || !planCode) return;
    setSaving(true);
    setError(null);
    try {
      const payload = await assignTenantSubscription(selectedSlug, {
        plan_code: planCode,
        status: "active",
        billing_cycle: "manual",
        manual_billing_notes: "Manual assignment from platform billing console.",
      });
      setDetail(payload);
      setMessage(`Subscription assigned to ${planCode}.`);
      await loadOverview();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not assign subscription.");
    } finally {
      setSaving(false);
    }
  }

  async function submitInvoice(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedSlug) return;
    setSaving(true);
    setError(null);
    try {
      await createSubscriptionInvoice(selectedSlug, {
        invoice_number: invoiceNumber.trim() || undefined,
        status: "issued",
        amount_paise: Math.round(Number(invoiceAmount || "0") * 100),
        notes: "Manual SaaS subscription invoice.",
      });
      setInvoiceAmount("0");
      setInvoiceNumber("");
      setMessage("Invoice recorded.");
      await Promise.all([loadOverview(), loadDetail(selectedSlug)]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create invoice.");
    } finally {
      setSaving(false);
    }
  }

  async function submitOverride(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedSlug || !overrideKey) return;
    setSaving(true);
    setError(null);
    try {
      const payload = await upsertPlanLimitOverride(selectedSlug, {
        limit_key: overrideKey,
        value: overrideValue.trim().toLowerCase() === "unlimited" ? null : Number(overrideValue || "0"),
        reason: "Manual platform override.",
      });
      setDetail(payload);
      setMessage("Plan limit override saved.");
      await loadOverview();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save limit override.");
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <Shell><Panel><p className="text-sm font-medium text-slate-600">Loading billing operations...</p></Panel></Shell>;

  if (error && !overview) {
    return (
      <Shell>
        <div className="rounded-3xl border border-red-200 bg-red-50 p-8 text-red-800 shadow-sm">
          <h1 className="text-xl font-semibold">Billing overview could not load</h1>
          <p className="mt-2 text-sm">{error}</p>
          <Link className="mt-5 inline-flex rounded-xl bg-white px-4 py-2 text-sm font-semibold text-red-700" href="/dashboard">
            Back to dashboard
          </Link>
        </div>
      </Shell>
    );
  }

  return (
    <Shell>
      <header className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Platform billing</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Subscription and plan limits</h1>
            <p className="mt-2 max-w-3xl text-sm text-slate-600">Manual-first SaaS billing console for plan assignment, invoices and visible soft limits. It does not delete content or contact a payment gateway.</p>
          </div>
          <button className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60" disabled={saving} onClick={seedPlans}>
            Seed default plans
          </button>
        </div>
      </header>

      {message ? <div className="mt-4 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">{message}</div> : null}
      {error ? <div className="mt-4 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div> : null}

      <section className="mt-6 grid gap-4 md:grid-cols-5">
        <Metric label="Institutions" value={String(overview?.summary.tenant_count ?? 0)} helper="Loaded in billing overview" />
        <Metric label="Active" value={String(overview?.summary.active ?? 0)} helper="No current billing warnings" />
        <Metric label="Warnings" value={String(overview?.summary.warning ?? 0)} helper="Needs review" />
        <Metric label="Over limit" value={String(overview?.summary.over_limit ?? 0)} helper="Soft blockers only" />
        <Metric label="Overdue" value={String(overview?.summary.overdue_invoices ?? 0)} helper="Manual invoice follow-up" />
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-[0.9fr_1.1fr]">
        <Panel>
          <div className="flex items-center justify-between gap-4">
            <h2 className="text-lg font-semibold text-slate-950">Institutions</h2>
            <StatusBadge value={`${plans.length} plans`} />
          </div>
          <div className="mt-4 space-y-2">
            {overview?.tenants.map((row) => (
              <button
                className={`w-full rounded-2xl border p-4 text-left transition ${selectedSlug === row.tenant.slug ? "border-blue-300 bg-blue-50" : "border-slate-200 bg-white hover:border-blue-200"}`}
                key={row.tenant.slug}
                onClick={() => setSelectedSlug(row.tenant.slug)}
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="font-semibold text-slate-950">{row.tenant.name}</p>
                    <p className="mt-1 text-sm text-slate-500">{row.tenant.slug} · {row.plan?.name ?? "No plan"}</p>
                  </div>
                  <StatusBadge value={row.status} />
                </div>
                <p className="mt-2 text-xs text-slate-500">{row.warnings[0] ?? row.blockers[0] ?? "Billing record is currently clear."}</p>
              </button>
            ))}
            {!overview?.tenants.length ? <p className="rounded-2xl border border-dashed border-slate-300 p-6 text-sm text-slate-500">No institutions found.</p> : null}
          </div>
        </Panel>

        <div className="space-y-6">
          <Panel>
            <div className="flex flex-col gap-2 md:flex-row md:items-start md:justify-between">
              <div>
                <h2 className="text-lg font-semibold text-slate-950">{selected?.tenant.name ?? "Select institution"}</h2>
                <p className="mt-1 text-sm text-slate-500">{selected?.tenant.slug ?? "No tenant selected"}</p>
              </div>
              {selected ? <StatusBadge value={selected.status} /> : null}
            </div>
            {selected ? (
              <>
                <div className="mt-4 grid gap-3 md:grid-cols-3">
                  <Mini label="Current plan" value={selected.plan?.name ?? "Not assigned"} />
                  <Mini label="Subscription" value={selected.subscription?.status ?? "none"} />
                  <Mini label="Invoices" value={`${selected.invoice_summary.total ?? 0} total`} />
                </div>
                {selected.warnings.length || selected.blockers.length ? (
                  <div className="mt-4 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
                    {[...selected.blockers, ...selected.warnings].map((item) => <p key={item}>• {item}</p>)}
                  </div>
                ) : null}
              </>
            ) : null}
          </Panel>

          <Panel>
            <h2 className="text-lg font-semibold text-slate-950">Plan limits</h2>
            <div className="mt-4 overflow-hidden rounded-2xl border border-slate-200">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-4 py-3">Limit</th><th className="px-4 py-3">Used</th><th className="px-4 py-3">Allowed</th><th className="px-4 py-3">Status</th></tr></thead>
                <tbody className="divide-y divide-slate-200">
                  {selected?.limits.limits.map((limit) => (
                    <tr key={limit.key}>
                      <td className="px-4 py-3"><p className="font-medium text-slate-900">{limit.label}</p><p className="text-xs text-slate-500">{limit.enforcement} enforcement</p></td>
                      <td className="px-4 py-3 text-slate-600">{limit.unit === "bytes" ? formatBytes(limit.used) : limit.used}</td>
                      <td className="px-4 py-3 text-slate-600">{limit.unlimited ? "Unlimited" : limit.unit === "bytes" ? formatBytes(limit.limit ?? 0) : limit.limit}</td>
                      <td className="px-4 py-3"><StatusBadge value={limit.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>

          <section className="grid gap-6 xl:grid-cols-3">
            <form className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm" onSubmit={submitSubscription}>
              <h3 className="font-semibold text-slate-950">Assign plan</h3>
              <select className="mt-3 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" value={planCode} onChange={(event) => setPlanCode(event.target.value)}>
                {plans.map((plan) => <option key={plan.code} value={plan.code}>{plan.name}</option>)}
              </select>
              <button className="mt-3 rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60" disabled={saving || !selectedSlug}>Assign</button>
            </form>

            <form className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm" onSubmit={submitInvoice}>
              <h3 className="font-semibold text-slate-950">Record invoice</h3>
              <input className="mt-3 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" placeholder="Invoice number optional" value={invoiceNumber} onChange={(event) => setInvoiceNumber(event.target.value)} />
              <input className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" placeholder="Amount in rupees" type="number" value={invoiceAmount} onChange={(event) => setInvoiceAmount(event.target.value)} />
              <button className="mt-3 rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60" disabled={saving || !selectedSlug}>Create</button>
            </form>

            <form className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm" onSubmit={submitOverride}>
              <h3 className="font-semibold text-slate-950">Limit override</h3>
              <select className="mt-3 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" value={overrideKey} onChange={(event) => setOverrideKey(event.target.value)}>
                {(selected?.limits.limits ?? []).map((limit) => <option key={limit.key} value={limit.key}>{limit.label}</option>)}
                {!selected ? <option value="custom_domains">Custom domains</option> : null}
              </select>
              <input className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" placeholder="Value or unlimited" value={overrideValue} onChange={(event) => setOverrideValue(event.target.value)} />
              <button className="mt-3 rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60" disabled={saving || !selectedSlug}>Save</button>
            </form>
          </section>

          <Panel>
            <h2 className="text-lg font-semibold text-slate-950">Recent invoices</h2>
            <div className="mt-4 space-y-2">
              {selected?.invoices.map((invoice) => (
                <div className="flex items-center justify-between gap-4 rounded-2xl border border-slate-200 p-4" key={invoice.id}>
                  <div><p className="font-medium text-slate-900">{invoice.invoice_number}</p><p className="text-sm text-slate-500">{invoice.issued_on ?? "Not issued"}</p></div>
                  <div className="text-right"><p className="font-semibold text-slate-900">{formatPaise(invoice.amount_paise, invoice.currency)}</p><StatusBadge value={invoice.status} /></div>
                </div>
              ))}
              {!selected?.invoices.length ? <p className="rounded-2xl border border-dashed border-slate-300 p-5 text-sm text-slate-500">No subscription invoices recorded.</p> : null}
            </div>
          </Panel>
        </div>
      </section>
    </Shell>
  );
}

function Shell({ children }: { children: ReactNode }) {
  return <main className="mx-auto max-w-7xl px-6 py-8">{children}</main>;
}

function Panel({ children }: { children: ReactNode }) {
  return <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">{children}</section>;
}

function Metric({ label, value, helper }: { label: string; value: string; helper: string }) {
  return <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm"><p className="text-sm font-medium text-slate-500">{label}</p><p className="mt-3 text-3xl font-bold text-slate-950">{value}</p><p className="mt-1 text-sm text-slate-500">{helper}</p></div>;
}

function Mini({ label, value }: { label: string; value: string }) {
  return <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4"><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p><p className="mt-2 font-semibold text-slate-950">{value}</p></div>;
}
