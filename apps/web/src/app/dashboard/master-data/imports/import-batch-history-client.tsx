"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError } from "../../../../lib/api-client";
import {
  deleteMasterDataImportBatch,
  fetchMasterDataImportBatchPage,
  type MasterDataImportBatch,
  type MasterDataImportBatchFilters,
  type MasterDataImportBatchPage,
} from "../../../../lib/master-data";

type BusyState = "loading" | "filter" | "delete" | null;

const emptyPage: MasterDataImportBatchPage = { count: 0, page: 1, page_size: 10, total_pages: 0, results: [] };

function errorText(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback;
}

function formatDate(value?: string): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString();
}

function statusLabel(batch: MasterDataImportBatch): string {
  return `${batch.mode} · ${batch.source_format} · ${batch.status}`;
}

export function ImportBatchHistoryClient() {
  const [page, setPage] = useState<MasterDataImportBatchPage>(emptyPage);
  const [filters, setFilters] = useState<MasterDataImportBatchFilters>({ page: 1, page_size: 10 });
  const [busy, setBusy] = useState<BusyState>("loading");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function load(nextFilters = filters, nextBusy: BusyState = "filter") {
    setBusy(nextBusy);
    setError(null);
    try {
      const result = await fetchMasterDataImportBatchPage(nextFilters);
      setPage(result);
      setFilters({ ...nextFilters, page: result.page, page_size: result.page_size });
    } catch (err) {
      setError(errorText(err, "Could not load import batch history."));
    } finally {
      setBusy(null);
    }
  }

  useEffect(() => {
    load(filters, "loading");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function updateFilter<K extends keyof MasterDataImportBatchFilters>(key: K, value: MasterDataImportBatchFilters[K]) {
    setFilters((current) => ({ ...current, [key]: value, page: 1 }));
  }

  function canDeletePreview(batch: MasterDataImportBatch): boolean {
    return batch.mode === "preview" && batch.dry_run;
  }

  async function deletePreviewBatch(batch: MasterDataImportBatch) {
    if (!canDeletePreview(batch)) return;
    const ok = window.confirm("Delete this preview batch report? This does not remove imported institution data and committed import batches cannot be deleted here.");
    if (!ok) return;
    setBusy("delete");
    setError(null);
    setMessage(null);
    try {
      await deleteMasterDataImportBatch(batch.id);
      setMessage("Preview batch report deleted.");
      await load(filters, "filter");
    } catch (err) {
      setError(errorText(err, "Could not delete this preview batch."));
    } finally {
      setBusy(null);
    }
  }

  const isBusy = busy !== null;

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Master data setup</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Import batch history</h1>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
              Filter preview and committed import batches, then open a detail record for grouped validation issues, mutation logs, and rollback status.
            </p>
          </div>
          <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" href="/dashboard/master-data">
            Back to import center
          </Link>
        </div>
      </header>

      {error ? <div className="mt-5 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div> : null}
      {message ? <div className="mt-5 rounded-2xl border border-green-200 bg-green-50 p-4 text-sm text-green-800">{message}</div> : null}

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="grid gap-3 md:grid-cols-6">
          <label className="text-sm font-medium text-slate-700">
            Mode
            <select className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" value={filters.mode ?? ""} onChange={(event) => updateFilter("mode", event.target.value || undefined)}>
              <option value="">All</option>
              <option value="preview">Preview</option>
              <option value="import">Import</option>
            </select>
          </label>
          <label className="text-sm font-medium text-slate-700">
            Format
            <select className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" value={filters.source_format ?? ""} onChange={(event) => updateFilter("source_format", event.target.value || undefined)}>
              <option value="">All</option>
              <option value="csv">CSV</option>
              <option value="xlsx">Excel</option>
            </select>
          </label>
          <label className="text-sm font-medium text-slate-700">
            Status
            <select className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" value={filters.status ?? ""} onChange={(event) => updateFilter("status", event.target.value || undefined)}>
              <option value="">All</option>
              <option value="completed">Completed</option>
              <option value="failed">Failed</option>
            </select>
          </label>
          <label className="text-sm font-medium text-slate-700">
            From
            <input className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" type="date" value={filters.date_from ?? ""} onChange={(event) => updateFilter("date_from", event.target.value || undefined)} />
          </label>
          <label className="text-sm font-medium text-slate-700">
            To
            <input className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" type="date" value={filters.date_to ?? ""} onChange={(event) => updateFilter("date_to", event.target.value || undefined)} />
          </label>
          <label className="mt-7 flex items-center gap-2 text-sm font-medium text-slate-700">
            <input type="checkbox" checked={Boolean(filters.has_errors)} onChange={(event) => updateFilter("has_errors", event.target.checked || undefined)} />
            Errors only
          </label>
        </div>
        <div className="mt-5 flex flex-wrap gap-3">
          <button disabled={isBusy} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:bg-slate-400" onClick={() => load({ ...filters, page: 1 })}>
            {busy === "filter" ? "Filtering..." : "Apply filters"}
          </button>
          <button disabled={isBusy} className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:text-slate-400" onClick={() => load({ page: 1, page_size: 10 })}>
            Clear filters
          </button>
        </div>
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold text-slate-950">Batches</h2>
            <p className="mt-1 text-sm text-slate-600">{page.count} batch record(s) found.</p>
          </div>
          <button disabled={isBusy} className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:text-slate-400" onClick={() => load(filters)}>
            Refresh
          </button>
        </div>
        <div className="mt-5 overflow-x-auto rounded-2xl border border-slate-200">
          <table className="min-w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">File</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Uploaded</th>
                <th className="px-4 py-3">Rows</th>
                <th className="px-4 py-3">Issues</th>
                <th className="px-4 py-3">Reconciliation</th>
                <th className="px-4 py-3">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {page.results.map((batch) => (
                <tr key={batch.id}>
                  <td className="px-4 py-4"><p className="font-semibold text-slate-950">{batch.original_filename || "Unnamed upload"}</p><p className="mt-1 text-xs text-slate-500">{batch.actor_email || "Unknown user"}</p></td>
                  <td className="whitespace-nowrap px-4 py-4 text-slate-700">{statusLabel(batch)}</td>
                  <td className="whitespace-nowrap px-4 py-4 text-slate-700">{formatDate(batch.created_at)}</td>
                  <td className="whitespace-nowrap px-4 py-4 text-slate-700">Ready {batch.rows_ready} · Imported {batch.rows_imported}</td>
                  <td className="whitespace-nowrap px-4 py-4 text-slate-700">Errors {batch.summary?.validation_error_count ?? batch.validation_errors.length} · Warnings {batch.summary?.warning_count ?? batch.warnings.length}</td>
                  <td className="whitespace-nowrap px-4 py-4 text-slate-700">Created {batch.summary?.created_records ?? 0} · Updated {batch.summary?.updated_records ?? 0}</td>
                  <td className="whitespace-nowrap px-4 py-4">
                    <div className="flex flex-wrap items-center gap-3">
                      <Link className="font-semibold text-blue-700 hover:text-blue-900" href={`/dashboard/master-data/imports/${batch.id}`}>Open detail</Link>
                      {canDeletePreview(batch) ? (
                        <button disabled={isBusy} className="font-semibold text-red-700 hover:text-red-900 disabled:text-slate-400" onClick={() => deletePreviewBatch(batch)}>
                          Delete preview
                        </button>
                      ) : null}
                    </div>
                  </td>
                </tr>
              ))}
              {!page.results.length ? <tr><td colSpan={7} className="px-4 py-8 text-center text-sm text-slate-500">No import batches match the selected filters.</td></tr> : null}
            </tbody>
          </table>
        </div>
        <div className="mt-5 flex items-center justify-between gap-3 text-sm text-slate-700">
          <button disabled={isBusy || page.page <= 1} className="rounded-xl border border-slate-300 px-4 py-2 font-semibold hover:bg-slate-50 disabled:text-slate-400" onClick={() => load({ ...filters, page: Math.max(1, page.page - 1) })}>Previous</button>
          <span>Page {page.page} of {page.total_pages || 1}</span>
          <button disabled={isBusy || page.page >= page.total_pages} className="rounded-xl border border-slate-300 px-4 py-2 font-semibold hover:bg-slate-50 disabled:text-slate-400" onClick={() => load({ ...filters, page: page.page + 1 })}>Next</button>
        </div>
      </section>
    </main>
  );
}
