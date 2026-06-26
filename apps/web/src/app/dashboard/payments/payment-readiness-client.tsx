"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { ApiError } from "../../../lib/api-client";
import {
  fetchPaymentGateways,
  fetchPaymentOrders,
  fetchPaymentSettings,
  fetchPaymentSummary,
  savePaymentSettings,
  simulateMockPayment,
  type PaymentGatewayItem,
  type PaymentOrderItem,
  type PaymentSettingsItem,
  type PaymentSummary,
} from "../../../lib/payment-admin";
import { StatusBadge } from "../../../components/StatusBadge";

interface State {
  summary: PaymentSummary;
  gateways: PaymentGatewayItem[];
  settings: PaymentSettingsItem[];
  orders: PaymentOrderItem[];
}

export function PaymentReadinessClient() {
  const [state, setState] = useState<State | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [secret, setSecret] = useState("local-demo-secret");

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [summary, gateways, settings, orders] = await Promise.all([
        fetchPaymentSummary(),
        fetchPaymentGateways(),
        fetchPaymentSettings(),
        fetchPaymentOrders(),
      ]);
      setState({ summary, gateways, settings, orders });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load payment readiness APIs. Check that the PAYMENTS module is enabled.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void load(); }, []);

  async function enableMockGateway(event: FormEvent) {
    event.preventDefault();
    setMessage(null);
    await savePaymentSettings({ gateway_code: "mock", config: { webhook_secret: secret }, is_enabled: true });
    setMessage("Mock gateway enabled for local testing.");
    await load();
  }

  async function simulate(order: PaymentOrderItem, status: "paid" | "failed") {
    setMessage(null);
    await simulateMockPayment(order.id, status);
    setMessage(`Order ${order.id.slice(0, 8)} marked ${status} through the mock local simulator.`);
    await load();
  }

  if (loading) return <PageShell><p className="text-sm text-slate-600">Loading payment readiness...</p></PageShell>;
  if (error || !state) return <PageShell><ErrorBox message={error ?? "Payments data unavailable."} onRetry={load} /></PageShell>;

  const mockSettings = state.settings.find((item) => item.gateway_code === "mock");

  return (
    <PageShell>
      <div className="flex flex-col gap-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Future module readiness</p>
          <h1 className="mt-1 text-2xl font-bold text-slate-950">Payments setup</h1>
          <p className="mt-2 text-sm text-slate-600">Local payment abstraction test screen. No real Indian payment gateway is contacted here.</p>
        </div>
        <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard/admissions">Admissions setup</Link>
      </div>

      {message ? <div className="mt-4 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">{message}</div> : null}

      <section className="mt-6 grid gap-4 md:grid-cols-4">
        <Metric label="Readiness" value={`${state.summary.readiness_percentage}%`} helper={`${state.summary.counts.enabled_gateways ?? 0} enabled gateways`} />
        <Metric label="Orders" value={String(state.summary.counts.orders ?? 0)} helper="All tenant payment orders" />
        <Metric label="Paid" value={String(state.summary.counts.paid_orders ?? 0)} helper={`₹${((state.summary.amounts.total_paid_paise ?? 0) / 100).toFixed(2)}`} />
        <Metric label="Pending" value={String(state.summary.counts.pending_orders ?? 0)} helper="Awaiting payment" />
      </section>

      {state.summary.missing_steps.length ? (
        <section className="mt-6 rounded-3xl border border-amber-200 bg-amber-50 p-6">
          <h2 className="font-semibold text-amber-950">Payment readiness gaps</h2>
          <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-amber-900">
            {state.summary.missing_steps.map((item) => <li key={item}>{item}</li>)}
          </ul>
        </section>
      ) : null}

      <section className="mt-6 grid gap-6 lg:grid-cols-[0.8fr_1.2fr]">
        <form className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm" onSubmit={enableMockGateway}>
          <h2 className="text-lg font-semibold text-slate-950">Mock gateway</h2>
          <p className="mt-2 text-sm text-slate-600">Use this only for local testing. Real Razorpay/Cashfree/PayU/CCAvenue/BillDesk integrations should remain disabled until production contracts and webhook security are finalized.</p>
          <label className="mt-4 block text-sm font-medium text-slate-700">Webhook secret<input className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" value={secret} onChange={(event) => setSecret(event.target.value)} /></label>
          <button className="mt-4 rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800">Enable mock gateway</button>
          <p className="mt-3 text-sm text-slate-500">Current state: <StatusBadge value={mockSettings?.is_enabled ? "enabled" : "disabled"} /></p>
        </form>

        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold text-slate-950">Gateway catalog</h2>
          <div className="mt-4 grid gap-3 md:grid-cols-2">
            {state.gateways.map((gateway) => (
              <div className="rounded-2xl border border-slate-200 p-4" key={gateway.code}>
                <div className="flex items-start justify-between gap-3"><div><p className="font-medium text-slate-900">{gateway.name}</p><p className="mt-1 text-sm text-slate-500">{gateway.code}</p></div><StatusBadge value={gateway.adapter_available ? "adapter" : "planned"} /></div>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-slate-950">Payment orders</h2>
        <div className="mt-4 overflow-hidden rounded-2xl border border-slate-200">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-4 py-3">Order</th><th className="px-4 py-3">Source</th><th className="px-4 py-3">Amount</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Receipt</th><th className="px-4 py-3">Actions</th></tr></thead>
            <tbody className="divide-y divide-slate-200">
              {state.orders.map((order) => (
                <tr key={order.id}>
                  <td className="px-4 py-3"><p className="font-medium text-slate-900">{order.id.slice(0, 8)}</p><p className="text-slate-500">{order.gateway_code}</p></td>
                  <td className="px-4 py-3 text-slate-600">{order.source_module}</td>
                  <td className="px-4 py-3 text-slate-600">₹{order.amount_rupees}</td>
                  <td className="px-4 py-3"><StatusBadge value={order.status} /></td>
                  <td className="px-4 py-3 text-slate-600">{order.receipt?.receipt_number ?? "—"}</td>
                  <td className="px-4 py-3"><div className="flex flex-wrap gap-2">{order.gateway_code === "mock" && ["created", "pending"].includes(order.status) ? <><button className="rounded-lg border px-3 py-1 font-semibold" onClick={() => simulate(order, "paid")}>Mark paid</button><button className="rounded-lg border px-3 py-1 font-semibold" onClick={() => simulate(order, "failed")}>Fail</button></> : null}</div></td>
                </tr>
              ))}
              {!state.orders.length ? <tr><td className="px-4 py-6 text-slate-500" colSpan={6}>No payment orders yet. Create one from the Admissions setup screen.</td></tr> : null}
            </tbody>
          </table>
        </div>
      </section>
    </PageShell>
  );
}

function PageShell({ children }: { children: ReactNode }) { return <main className="mx-auto max-w-7xl px-6 py-8">{children}</main>; }
function Metric({ label, value, helper }: { label: string; value: string; helper: string }) { return <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm"><p className="text-sm font-medium text-slate-500">{label}</p><p className="mt-3 text-3xl font-bold text-slate-950">{value}</p><p className="mt-1 text-sm text-slate-500">{helper}</p></div>; }
function ErrorBox({ message, onRetry }: { message: string; onRetry: () => void }) { return <div className="rounded-3xl border border-red-200 bg-red-50 p-6 text-red-800"><h1 className="text-lg font-semibold">Payments screen unavailable</h1><p className="mt-2 text-sm">{message}</p><button className="mt-4 rounded-xl bg-red-700 px-4 py-2 text-sm font-semibold text-white" onClick={onRetry}>Retry</button></div>; }
