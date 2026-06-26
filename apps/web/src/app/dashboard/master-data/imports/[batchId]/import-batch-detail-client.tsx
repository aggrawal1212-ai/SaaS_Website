"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../../../lib/api-client";
import {
  downloadMasterDataBatchErrorReport,
  fetchMasterDataImportBatch,
  rollbackMasterDataImportBatch,
  type MasterDataImportBatch,
  type MasterDataIssue,
  type MasterDataRollbackResult,
} from "../../../../../lib/master-data";

type BusyState = "loading" | "download" | "rollback" | null;

function errorText(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback;
}

function formatDate(value?: string): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
}

function n(value?: number): number {
  return typeof value === "number" ? value : 0;
}

function issueLocation(issue: MasterDataIssue): string {
  const parts = [issue.sheet, issue.row ? `row ${issue.row}` : undefined, issue.column].filter(Boolean);
  return parts.length ? parts.join(" · ") : "Workbook";
}

function displayValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") return String(value);
  return JSON.stringify(value);
}

export function ImportBatchDetailClient({ batchId }: { batchId: string }) {
  const [batch, setBatch] = useState<MasterDataImportBatch | null>(null);
  const [rollbackResult, setRollbackResult] = useState<MasterDataRollbackResult | null>(null);
  const [busy, setBusy] = useState<BusyState>("loading");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function load(nextBusy: BusyState = "loading") {
    setBusy(nextBusy);
    setError(null);
    try {
      setBatch(await fetchMasterDataImportBatch(batchId));
    } catch (err) {
      setError(errorText(err, "Could not load import batch detail."));
    } finally {
      setBusy(null);
    }
  }

  useEffect(() => {
    load("loading");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [batchId]);

  const rollback = rollbackResult ?? batch?.rollback ?? batch?.report?.rollback;
  const summary = batch?.summary;
  const canRollback = Boolean(
    batch && batch.mode === "import" && !batch.dry_run && n(summary?.rollback_supported_created_records) > 0 && rollback?.status !== "completed",
  );

  const mutationLog = useMemo(() => batch?.mutation_log ?? batch?.report?.mutation_log ?? [], [batch]);

  async function downloadErrorReport() {
    setBusy("download");
    setError(null);
    setMessage(null);
    try {
      await downloadMasterDataBatchErrorReport(batchId);
      setMessage("Batch error report downloaded as JSON.");
    } catch (err) {
      setError(errorText(err, "Could not download the batch error report."));
    } finally {
      setBusy(null);
    }
  }

  async function rollbackBatch() {
    if (!batch || !canRollback) return;
    const ok = window.confirm(
      "Rollback deletes only records created by this import batch. Updated records are not reverted, and records modified after import are skipped. Continue?",
    );
    if (!ok) return;
    setBusy("rollback");
    setError(null);
    setMessage(null);
    try {
      const result = await rollbackMasterDataImportBatch(batch.id);
      setRollbackResult(result);
      setMessage(`Rollback ${result.status}. Deleted ${result.deleted_count}; skipped ${result.skipped_count}; blocked ${result.blocked_count}.`);
      await load(null);
    } catch (err) {
      setError(errorText(err, "Could not rollback this import batch."));
    } finally {
      setBusy(null);
    }
  }

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Master data setup</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Import batch detail</h1>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
              Review validation groups, reconciliation counters, mutation history, and rollback status for one tenant-scoped import batch.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" href="/dashboard/master-data/imports">
              Import history
            </Link>
            <Link className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800" href="/dashboard/master-data">
              Import center
            </Link>
          </div>
        </div>
      </header>

      {error ? <div className="mt-5 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div> : null}
      {message ? <div className="mt-5 rounded-2xl border border-green-200 bg-green-50 p-4 text-sm text-green-800">{message}</div> : null}

      {busy === "loading" ? <div className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 text-sm text-slate-600 shadow-sm">Loading batch detail...</div> : null}
      {!busy && !batch ? <div className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 text-sm text-slate-600 shadow-sm">No batch detail available.</div> : null}

      {batch ? (
        <>
          <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
              <div>
                <h2 className="text-xl font-semibold text-slate-950">{batch.original_filename || "Unnamed upload"}</h2>
                <p className="mt-1 text-sm text-slate-600">Uploaded {formatDate(batch.created_at)} by {batch.actor_email || "Unknown user"}</p>
              </div>
              <div className="flex flex-wrap gap-3">
                <button disabled={busy !== null} className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:text-slate-400" onClick={downloadErrorReport}>
                  {busy === "download" ? "Downloading..." : "Download JSON error report"}
                </button>
                <button disabled={busy !== null || !canRollback} className="rounded-xl bg-red-700 px-4 py-2 text-sm font-semibold text-white hover:bg-red-800 disabled:bg-slate-400" onClick={rollbackBatch}>
                  {busy === "rollback" ? "Rolling back..." : `Rollback created records (${n(summary?.rollback_supported_created_records)})`}
                </button>
              </div>
            </div>
            <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Metric label="Mode" value={batch.mode} />
              <Metric label="Status" value={batch.status} />
              <Metric label="Source" value={batch.source_format} />
              <Metric label="Rows imported" value={batch.rows_imported} />
              <Metric label="Rows ready" value={batch.rows_ready} />
              <Metric label="Errors" value={summary?.validation_error_count ?? batch.validation_errors.length} />
              <Metric label="Warnings" value={summary?.warning_count ?? batch.warnings.length} />
              <Metric label="Skipped" value={summary?.skipped_row_count ?? batch.skipped_rows.length} />
              <Metric label="Created records" value={summary?.created_records ?? 0} />
              <Metric label="Updated records" value={summary?.updated_records ?? 0} />
              <Metric label="Rollback status" value={summary?.rollback_status ?? "not_started"} />
              <Metric label="Mutations" value={summary?.mutation_count ?? mutationLog.length} />
            </div>
            <div className="mt-5 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-900">
              Rollback remains conservative: it deletes created records only when they still belong to this institution and were not modified after import. Updated records are reported but not reverted.
            </div>
          </section>

          {rollback ? <RollbackPanel rollback={rollback} /> : null}
          <IssueGroupPanel groups={batch.issues_by_sheet ?? []} validationErrors={batch.validation_errors} warnings={batch.warnings} skippedRows={batch.skipped_rows} />
          <CounterPanel title="Sheet counters" values={summary?.sheet_counters ?? batch.report?.sheet_counters ?? {}} />
          <CounterPanel title="Model action counters" values={summary?.model_action_counters ?? batch.report?.model_action_counters ?? {}} />
          <MutationLogPanel entries={mutationLog} />
        </>
      ) : null}
    </main>
  );
}

function Metric({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-2 text-lg font-bold text-slate-950">{value}</p>
    </div>
  );
}

function RollbackPanel({ rollback }: { rollback: MasterDataRollbackResult }) {
  return (
    <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-xl font-semibold text-slate-950">Rollback result</h2>
      <p className="mt-1 text-sm text-slate-600">Status: {rollback.status}{rollback.rolled_back_at ? ` · ${formatDate(rollback.rolled_back_at)}` : ""}</p>
      {rollback.reason ? <p className="mt-3 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700">{rollback.reason}</p> : null}
      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <Metric label="Deleted" value={rollback.deleted_count} />
        <Metric label="Skipped" value={rollback.skipped_count} />
        <Metric label="Blocked" value={rollback.blocked_count} />
      </div>
      <RollbackList title="Deleted records" rows={rollback.deleted ?? []} />
      <RollbackList title="Skipped records" rows={rollback.skipped ?? []} />
      <RollbackList title="Blocked records" rows={rollback.blocked ?? []} />
    </section>
  );
}

function RollbackList({ title, rows }: { title: string; rows: Array<Record<string, string>> }) {
  if (!rows.length) return null;
  return (
    <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-4">
      <p className="text-sm font-semibold text-slate-950">{title}</p>
      <div className="mt-3 grid gap-2">
        {rows.slice(0, 30).map((row, index) => (
          <p key={`${title}-${index}`} className="rounded-xl bg-slate-50 px-3 py-2 text-xs text-slate-700">
            <span className="font-semibold text-slate-900">{row.model || "Record"}</span> · {row.display || row.id || "—"}{row.reason ? ` · ${row.reason}` : ""}
          </p>
        ))}
      </div>
    </div>
  );
}

function IssueGroupPanel({ groups, validationErrors, warnings, skippedRows }: { groups: Array<{ sheet: string; count: number; issues: MasterDataIssue[] }>; validationErrors: MasterDataIssue[]; warnings: MasterDataIssue[]; skippedRows: MasterDataIssue[] }) {
  const fallback = groups.length ? groups : [{ sheet: "Workbook", count: validationErrors.length + warnings.length + skippedRows.length, issues: [...validationErrors, ...warnings, ...skippedRows] }];
  return (
    <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-xl font-semibold text-slate-950">Validation groups</h2>
      <p className="mt-1 text-sm text-slate-600">Issues are grouped by workbook sheet so large import reports are easier to triage.</p>
      <div className="mt-5 space-y-4">
        {fallback.map((group) => (
          <div key={group.sheet} className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
            <p className="text-sm font-semibold text-slate-950">{group.sheet} · {group.count} issue(s)</p>
            <div className="mt-3 space-y-2">
              {group.issues.slice(0, 25).map((issue, index) => (
                <p key={`${group.sheet}-${index}-${issue.reason}`} className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700">
                  <span className="font-semibold text-slate-900">{issueLocation(issue)}:</span> {issue.reason}
                </p>
              ))}
              {group.issues.length > 25 ? <p className="text-xs text-slate-500">Showing first 25 of {group.issues.length}. Download the JSON error report for the full list.</p> : null}
            </div>
          </div>
        ))}
        {!fallback[0]?.issues.length ? <p className="rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-slate-500">No validation errors, warnings, or skipped rows recorded for this batch.</p> : null}
      </div>
    </section>
  );
}

function CounterPanel({ title, values }: { title: string; values: Record<string, unknown> }) {
  if (!Object.keys(values).length) return null;
  return (
    <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-xl font-semibold text-slate-950">{title}</h2>
      <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {Object.entries(values).map(([key, value]) => <p key={key} className="rounded-xl bg-slate-50 px-3 py-2 text-sm text-slate-700"><span className="font-semibold text-slate-900">{key}</span>: {displayValue(value)}</p>)}
      </div>
    </section>
  );
}

function MutationLogPanel({ entries }: { entries: Array<Record<string, unknown>> }) {
  return (
    <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-xl font-semibold text-slate-950">Mutation log</h2>
      <p className="mt-1 text-sm text-slate-600">Created and updated records reported by the backend import lifecycle.</p>
      <div className="mt-5 overflow-x-auto rounded-2xl border border-slate-200">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-4 py-3">Sheet</th><th className="px-4 py-3">Model</th><th className="px-4 py-3">Action</th><th className="px-4 py-3">Display</th><th className="px-4 py-3">Rollback</th></tr></thead>
          <tbody className="divide-y divide-slate-200">
            {entries.slice(0, 100).map((entry, index) => (
              <tr key={`${entry.id ?? index}-${entry.model ?? "model"}`}>
                <td className="px-4 py-3 text-slate-700">{displayValue(entry.sheet)}</td>
                <td className="px-4 py-3 text-slate-700">{displayValue(entry.model)}</td>
                <td className="px-4 py-3 text-slate-700">{displayValue(entry.action)}</td>
                <td className="px-4 py-3 text-slate-700">{displayValue(entry.display)}</td>
                <td className="px-4 py-3 text-slate-700">{entry.rollback_supported ? "Supported" : "Not supported"}</td>
              </tr>
            ))}
            {!entries.length ? <tr><td colSpan={5} className="px-4 py-8 text-center text-sm text-slate-500">No mutation log entries recorded for this batch.</td></tr> : null}
          </tbody>
        </table>
      </div>
      {entries.length > 100 ? <p className="mt-3 text-sm text-slate-500">Showing first 100 of {entries.length} mutation entries.</p> : null}
    </section>
  );
}
