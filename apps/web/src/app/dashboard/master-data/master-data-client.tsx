"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../lib/api-client";
import {
  createMasterDataColumn,
  deleteMasterDataColumn,
  downloadMasterDataBatchErrorReport,
  downloadMasterDataExportXlsx,
  downloadMasterDataSampleCsv,
  downloadMasterDataSampleXlsx,
  fetchMasterDataImportBatch,
  fetchMasterDataImportBatches,
  fetchMasterDataSchema,
  importMasterData,
  previewMasterData,
  resetMasterDataSchema,
  rollbackMasterDataImportBatch,
  updateMasterDataColumn,
  type MasterDataColumn,
  type MasterDataColumnSuggestion,
  type MasterDataImportBatch,
  type MasterDataImportResult,
  type MasterDataIssue,
  type MasterDataRollbackResult,
  type MasterDataSchema,
} from "../../../lib/master-data";

type ColumnDraft = {
  id?: string;
  label: string;
  canonical_field: string;
  target_entity: "department" | "person" | "both" | "metadata";
  data_type: "text" | "long_text" | "email" | "phone" | "number" | "date" | "url";
  is_required: boolean;
  is_active: boolean;
  sequence: number;
  help_text: string;
  sample_value: string;
  aliasesText: string;
};

type BusyAction = "schema" | "column" | "download" | "preview" | "import" | "batch" | "rollback" | null;

const emptyDraft: ColumnDraft = {
  label: "",
  canonical_field: "other",
  target_entity: "person",
  data_type: "text",
  is_required: false,
  is_active: true,
  sequence: 100,
  help_text: "",
  sample_value: "",
  aliasesText: "",
};

const targetLabels: Record<string, string> = {
  department: "Department / centre",
  person: "Faculty / staff",
  both: "Both",
  metadata: "Reference only",
};

const dataTypeLabels: Record<string, string> = {
  text: "Text",
  long_text: "Long text",
  email: "Email",
  phone: "Phone",
  number: "Number",
  date: "Date",
  url: "URL",
};

const workbookSheetNames = [
  "Departments and people",
  "Programmes",
  "Fee Structures",
  "Committees and Cells",
  "Facilities",
  "Document Categories",
  "Documents",
  "Disclosure Items",
  "Disclosure Attachments",
];

function draftFromColumn(column: MasterDataColumn): ColumnDraft {
  return {
    id: column.id,
    label: column.label,
    canonical_field: column.canonical_field,
    target_entity: column.target_entity,
    data_type: column.data_type,
    is_required: column.is_required,
    is_active: column.is_active,
    sequence: column.sequence,
    help_text: column.help_text,
    sample_value: column.sample_value,
    aliasesText: (column.aliases ?? []).join(", "),
  };
}

function draftFromSuggestion(suggestion: MasterDataColumnSuggestion): ColumnDraft {
  return {
    ...emptyDraft,
    label: suggestion.label,
    canonical_field: suggestion.canonical_field,
    target_entity: suggestion.target_entity,
    data_type: suggestion.data_type,
    help_text: suggestion.help_text,
    sample_value: suggestion.sample_value,
  };
}

function aliases(value: string): string[] {
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}

function errorText(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback;
}

function issueLocation(issue: MasterDataIssue): string {
  const parts = [issue.sheet, issue.row ? `row ${issue.row}` : undefined, issue.column].filter(Boolean);
  return parts.length ? parts.join(" · ") : "Workbook";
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

function rollbackSupportedCount(batch: MasterDataImportBatch | null): number {
  return n(batch?.report?.reconciliation?.rollback_supported_created_records ?? batch?.reconciliation?.rollback_supported_created_records);
}

function rollbackSummary(batch: MasterDataImportBatch | null): MasterDataRollbackResult | undefined {
  return batch?.report?.rollback;
}

export function MasterDataClient() {
  const [schema, setSchema] = useState<MasterDataSchema | null>(null);
  const [draft, setDraft] = useState<ColumnDraft>(emptyDraft);
  const [file, setFile] = useState<File | null>(null);
  const [generatePages, setGeneratePages] = useState(true);
  const [publishPages, setPublishPages] = useState(false);
  const [preview, setPreview] = useState<MasterDataImportResult | null>(null);
  const [result, setResult] = useState<MasterDataImportResult | null>(null);
  const [batches, setBatches] = useState<MasterDataImportBatch[]>([]);
  const [selectedBatch, setSelectedBatch] = useState<MasterDataImportBatch | null>(null);
  const [rollbackResult, setRollbackResult] = useState<MasterDataRollbackResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<BusyAction>(null);

  const activeColumns = useMemo(
    () => (schema?.columns ?? []).filter((column) => column.is_active).sort((a, b) => a.sequence - b.sequence),
    [schema],
  );
  const inactiveColumns = useMemo(() => (schema?.columns ?? []).filter((column) => !column.is_active), [schema]);
  const suggestionLabels = useMemo(() => new Set((schema?.columns ?? []).map((column) => column.label.toLowerCase())), [schema]);
  const isBusy = busy !== null;

  async function loadSchema() {
    setLoading(true);
    setError(null);
    try {
      setSchema(await fetchMasterDataSchema());
    } catch (err) {
      setError(errorText(err, "Could not load the master-data configuration."));
      if (err instanceof ApiError && err.status === 401) window.location.href = "/auth/login";
    } finally {
      setLoading(false);
    }
  }

  async function loadBatches(selectId?: string) {
    setError(null);
    try {
      const items = await fetchMasterDataImportBatches();
      setBatches(items);
      const nextSelected = selectId ? items.find((item) => item.id === selectId) : items.find((item) => item.id === selectedBatch?.id);
      if (nextSelected) {
        await selectBatch(nextSelected.id, false);
      } else if (!selectedBatch && items.length) {
        setSelectedBatch(items[0]);
      }
    } catch (err) {
      setError(errorText(err, "Could not load previous import batches."));
    }
  }

  async function selectBatch(id: string, showBusy = true) {
    if (showBusy) setBusy("batch");
    setError(null);
    setRollbackResult(null);
    try {
      setSelectedBatch(await fetchMasterDataImportBatch(id));
    } catch (err) {
      setError(errorText(err, "Could not load the selected import batch."));
    } finally {
      if (showBusy) setBusy(null);
    }
  }

  useEffect(() => {
    loadSchema();
    loadBatches();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function saveColumn() {
    if (!draft.label.trim()) {
      setError("Column label is required.");
      return;
    }
    setBusy("column");
    setError(null);
    setMessage(null);
    try {
      const payload = {
        label: draft.label.trim(),
        canonical_field: draft.canonical_field,
        target_entity: draft.target_entity,
        data_type: draft.data_type,
        is_required: draft.is_required,
        is_active: draft.is_active,
        sequence: Number(draft.sequence) || 100,
        help_text: draft.help_text,
        sample_value: draft.sample_value,
        aliases: aliases(draft.aliasesText),
      };
      if (draft.id) {
        await updateMasterDataColumn(draft.id, payload);
        setMessage("Column updated.");
      } else {
        await createMasterDataColumn(payload);
        setMessage("Column added.");
      }
      setDraft(emptyDraft);
      await loadSchema();
    } catch (err) {
      setError(errorText(err, "Could not save the column."));
    } finally {
      setBusy(null);
    }
  }

  async function removeColumn(column: MasterDataColumn) {
    setBusy("column");
    setError(null);
    setMessage(null);
    try {
      await deleteMasterDataColumn(column.id);
      setMessage(column.is_system ? "System column disabled." : "Column deleted.");
      await loadSchema();
    } catch (err) {
      setError(errorText(err, "Could not delete the column."));
    } finally {
      setBusy(null);
    }
  }

  async function handleReset() {
    setBusy("schema");
    setError(null);
    setMessage(null);
    try {
      setSchema(await resetMasterDataSchema());
      setMessage("Default required columns restored. Custom columns were kept unless you deleted them earlier.");
    } catch (err) {
      setError(errorText(err, "Could not reset default columns."));
    } finally {
      setBusy(null);
    }
  }

  async function handleDownload(kind: "csv" | "sample-xlsx" | "export-xlsx" | "error-report") {
    setBusy("download");
    setError(null);
    setMessage(null);
    try {
      if (kind === "csv") {
        await downloadMasterDataSampleCsv();
        setMessage("Sample CSV downloaded from the currently saved sheet format.");
      } else if (kind === "sample-xlsx") {
        await downloadMasterDataSampleXlsx();
        setMessage("Sample Excel workbook downloaded with all current import sheets.");
      } else if (kind === "export-xlsx") {
        await downloadMasterDataExportXlsx();
        setMessage("Current institution data exported as an Excel workbook.");
      } else if (selectedBatch) {
        await downloadMasterDataBatchErrorReport(selectedBatch.id);
        setMessage("Batch error report downloaded as JSON.");
      }
    } catch {
      setError("Could not download the requested file.");
    } finally {
      setBusy(null);
    }
  }

  async function handlePreview() {
    if (!file) {
      setError("Select a CSV or Excel workbook before preview.");
      return;
    }
    setBusy("preview");
    setError(null);
    setMessage(null);
    setPreview(null);
    setResult(null);
    try {
      const nextPreview = await previewMasterData(file, { generatePages, publishPages });
      setPreview(nextPreview);
      setMessage(nextPreview.validation_errors.length ? "Preview finished with validation errors. No database records were changed." : "Preview prepared. No database records were changed.");
      if (nextPreview.import_batch_id) await loadBatches(nextPreview.import_batch_id);
      else await loadBatches();
    } catch (err) {
      setError(errorText(err, "Could not preview the uploaded file."));
    } finally {
      setBusy(null);
    }
  }

  async function handleImport() {
    if (!file) {
      setError("Select a CSV or Excel workbook before importing.");
      return;
    }
    setBusy("import");
    setError(null);
    setMessage(null);
    setResult(null);
    try {
      const nextResult = await importMasterData(file, { generatePages, publishPages });
      setResult(nextResult);
      setMessage("Import completed. Review the saved batch summary and generated draft content before publishing.");
      await loadSchema();
      if (nextResult.import_batch_id) await loadBatches(nextResult.import_batch_id);
      else await loadBatches();
    } catch (err) {
      setError(errorText(err, "Could not import the uploaded file."));
    } finally {
      setBusy(null);
    }
  }

  async function handleRollback() {
    if (!selectedBatch) return;
    const supported = rollbackSupportedCount(selectedBatch);
    if (!supported) {
      setError("This batch does not have created records eligible for rollback.");
      return;
    }
    const ok = window.confirm(
      "Rollback deletes only records created by this import batch. Updated records are not reverted, and records modified after import are skipped. Continue?",
    );
    if (!ok) return;
    setBusy("rollback");
    setError(null);
    setMessage(null);
    setRollbackResult(null);
    try {
      const rollback = await rollbackMasterDataImportBatch(selectedBatch.id);
      setRollbackResult(rollback);
      setMessage(`Rollback ${rollback.status}. Deleted ${rollback.deleted_count} created record(s); skipped ${rollback.skipped_count}; blocked ${rollback.blocked_count}.`);
      await loadBatches(selectedBatch.id);
    } catch (err) {
      setError(errorText(err, "Could not rollback the selected import batch."));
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
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Institution import center</h1>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
              Configure the Sheet Format, download a sample workbook, preview uploaded data, commit the import, and review saved batch reports. Excel import now covers academic data, committees, facilities, documents, and disclosures.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" href="/dashboard/website">
              Website setup
            </Link>
            <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" href="/dashboard/master-data/imports">
              Import history
            </Link>
            <Link className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800" href="/dashboard/documents">
              Review documents
            </Link>
          </div>
        </div>
      </header>

      {error ? <div className="mt-5 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div> : null}
      {message ? <div className="mt-5 rounded-2xl border border-green-200 bg-green-50 p-4 text-sm text-green-800">{message}</div> : null}

      <section className="mt-6 grid gap-6 lg:grid-cols-[0.9fr_1.1fr]">
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-xl font-semibold text-slate-950">1. Configure Sheet Format</h2>
          <p className="mt-1 text-sm leading-6 text-slate-600">
            Standard columns are protected so imports remain reliable. Optional columns can be added, edited, disabled, or deleted.
          </p>
          <div className="mt-5 grid gap-3 sm:grid-cols-2">
            <label className="text-sm font-medium text-slate-700">
              Column label
              <input className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" value={draft.label} onChange={(event) => setDraft({ ...draft, label: event.target.value })} placeholder="Research Area" />
            </label>
            <label className="text-sm font-medium text-slate-700">
              Data type
              <select className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" value={draft.data_type} onChange={(event) => setDraft({ ...draft, data_type: event.target.value as ColumnDraft["data_type"] })}>
                {Object.entries(dataTypeLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select>
            </label>
            <label className="text-sm font-medium text-slate-700">
              Applies to
              <select className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" value={draft.target_entity} onChange={(event) => setDraft({ ...draft, target_entity: event.target.value as ColumnDraft["target_entity"] })}>
                {Object.entries(targetLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select>
            </label>
            <label className="text-sm font-medium text-slate-700">
              Display order
              <input className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" type="number" value={draft.sequence} onChange={(event) => setDraft({ ...draft, sequence: Number(event.target.value) })} />
            </label>
            <label className="text-sm font-medium text-slate-700 sm:col-span-2">
              Sample value
              <input className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" value={draft.sample_value} onChange={(event) => setDraft({ ...draft, sample_value: event.target.value })} placeholder="Photovoltaic materials" />
            </label>
            <label className="text-sm font-medium text-slate-700 sm:col-span-2">
              Help text
              <textarea className="mt-2 min-h-20 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" value={draft.help_text} onChange={(event) => setDraft({ ...draft, help_text: event.target.value })} />
            </label>
            <label className="text-sm font-medium text-slate-700 sm:col-span-2">
              Accepted alternate header names, comma separated
              <input className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" value={draft.aliasesText} onChange={(event) => setDraft({ ...draft, aliasesText: event.target.value })} placeholder="Research Area, Area of Research" />
            </label>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-4 text-sm text-slate-700">
            <label className="flex items-center gap-2"><input type="checkbox" checked={draft.is_required} onChange={(event) => setDraft({ ...draft, is_required: event.target.checked })} /> Required</label>
            <label className="flex items-center gap-2"><input type="checkbox" checked={draft.is_active} onChange={(event) => setDraft({ ...draft, is_active: event.target.checked })} /> Active</label>
          </div>
          <div className="mt-5 flex flex-wrap gap-3">
            <button disabled={isBusy} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:bg-slate-400" onClick={saveColumn}>{draft.id ? "Update column" : "Add column"}</button>
            {draft.id ? <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" onClick={() => setDraft(emptyDraft)}>Cancel edit</button> : null}
            <button disabled={isBusy} className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:text-slate-400" onClick={handleReset}>Restore default columns</button>
          </div>
        </div>

        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-xl font-semibold text-slate-950">Recommended academic columns</h2>
          <p className="mt-1 text-sm leading-6 text-slate-600">These cover common university website needs. Add only what the institution wants to maintain.</p>
          <div className="mt-5 grid gap-3 sm:grid-cols-2">
            {(schema?.optional_column_suggestions ?? []).filter((suggestion) => !suggestionLabels.has(suggestion.label.toLowerCase())).slice(0, 18).map((suggestion) => (
              <button key={suggestion.label} className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-left hover:border-blue-300 hover:bg-blue-50" onClick={() => setDraft(draftFromSuggestion(suggestion))}>
                <p className="text-sm font-semibold text-slate-950">{suggestion.label}</p>
                <p className="mt-1 text-xs leading-5 text-slate-600">{suggestion.help_text}</p>
              </button>
            ))}
          </div>
        </div>
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="text-xl font-semibold text-slate-950">2. Current saved Sheet Format</h2>
            <p className="mt-1 text-sm text-slate-600">The sample files and import preview use these active columns for the departments and people sheet.</p>
          </div>
          <div className="flex flex-wrap gap-3">
            <button disabled={isBusy || loading} className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:text-slate-400" onClick={() => handleDownload("csv")}>Download CSV</button>
            <button disabled={isBusy || loading} className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:bg-slate-400" onClick={() => handleDownload("sample-xlsx")}>Download Excel sample</button>
          </div>
        </div>
        <div className="mt-5 overflow-x-auto rounded-2xl border border-slate-200">
          <table className="min-w-full text-left text-xs">
            <thead className="bg-slate-50 uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-3 py-3">Column</th>
                <th className="px-3 py-3">Type</th>
                <th className="px-3 py-3">Applies to</th>
                <th className="px-3 py-3">Required</th>
                <th className="px-3 py-3">Sample</th>
                <th className="px-3 py-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {activeColumns.map((column) => (
                <tr key={column.id}>
                  <td className="px-3 py-3"><span className="font-semibold text-slate-900">{column.label}</span>{column.is_system ? <span className="ml-2 rounded-full bg-slate-100 px-2 py-1 text-[10px] font-semibold uppercase text-slate-500">System</span> : null}<p className="mt-1 text-slate-500">{column.help_text}</p></td>
                  <td className="whitespace-nowrap px-3 py-3 text-slate-700">{dataTypeLabels[column.data_type]}</td>
                  <td className="whitespace-nowrap px-3 py-3 text-slate-700">{targetLabels[column.target_entity]}</td>
                  <td className="whitespace-nowrap px-3 py-3 text-slate-700">{column.is_required ? "Yes" : "No"}</td>
                  <td className="whitespace-nowrap px-3 py-3 text-slate-700">{column.sample_value}</td>
                  <td className="whitespace-nowrap px-3 py-3"><button className="mr-3 text-sm font-semibold text-blue-700" onClick={() => setDraft(draftFromColumn(column))}>Edit</button><button className="text-sm font-semibold text-red-700" onClick={() => removeColumn(column)}>{column.is_system ? "Disable" : "Delete"}</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {inactiveColumns.length ? (
          <div className="mt-4 rounded-2xl border border-slate-200 bg-slate-50 p-4">
            <p className="text-sm font-semibold text-slate-800">Inactive columns</p>
            <div className="mt-3 flex flex-wrap gap-2">
              {inactiveColumns.map((column) => <button key={column.id} className="rounded-full border border-slate-300 bg-white px-3 py-1 text-xs font-semibold text-slate-700" onClick={() => setDraft(draftFromColumn({ ...column, is_active: true }))}>Enable {column.label}</button>)}
            </div>
          </div>
        ) : null}
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-[0.95fr_1.05fr]">
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-xl font-semibold text-slate-950">3. Sample workbook coverage</h2>
          <p className="mt-1 text-sm text-slate-600">The Excel sample is the recommended format for production imports because it supports multiple sheets.</p>
          <div className="mt-5 grid gap-2 sm:grid-cols-2">
            {workbookSheetNames.map((name) => <p key={name} className="rounded-2xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm font-semibold text-blue-900">{name}</p>)}
          </div>
          <div className="mt-5 overflow-x-auto rounded-2xl border border-slate-200">
            <table className="min-w-full text-left text-xs">
              <thead className="bg-slate-50 uppercase tracking-wide text-slate-500"><tr>{(schema?.active_column_labels ?? []).map((column) => <th key={column} className="whitespace-nowrap px-3 py-3">{column}</th>)}</tr></thead>
              <tbody className="divide-y divide-slate-200">
                {(schema?.sample_rows ?? []).map((row, index) => <tr key={index}>{(schema?.active_column_labels ?? []).map((column) => <td key={`${index}-${column}`} className="whitespace-nowrap px-3 py-3 text-slate-700">{row[column] ?? ""}</td>)}</tr>)}
              </tbody>
            </table>
          </div>
          <div className="mt-5 space-y-2">{(schema?.preview_rules ?? []).map((rule) => <p key={rule} className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700">{rule}</p>)}</div>
        </div>

        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-xl font-semibold text-slate-950">4. Import Preview and commit</h2>
          <p className="mt-1 text-sm leading-6 text-slate-600">Upload a CSV or Excel workbook. Preview does not change database records. Import saves a batch report for later review.</p>
          <input className="mt-5 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" type="file" accept=".csv,text/csv,.xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" onChange={(event) => { setFile(event.target.files?.[0] ?? null); setPreview(null); setResult(null); }} />
          <label className="mt-4 flex items-center gap-3 text-sm text-slate-700"><input type="checkbox" checked={generatePages} onChange={(event) => setGeneratePages(event.target.checked)} /> Generate or update department pages</label>
          <label className="mt-3 flex items-center gap-3 text-sm text-slate-700"><input type="checkbox" checked={publishPages} onChange={(event) => setPublishPages(event.target.checked)} /> Publish generated pages immediately</label>
          <div className="mt-4 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-900">
            Document and disclosure imports update metadata and mappings only. Binary file upload is still handled through the document library.
          </div>
          <div className="mt-5 flex flex-wrap gap-3">
            <button disabled={isBusy} className="rounded-xl border border-blue-300 px-4 py-2 text-sm font-semibold text-blue-700 hover:bg-blue-50 disabled:text-slate-400" onClick={handlePreview}>{busy === "preview" ? "Preparing..." : "Preview import"}</button>
            <button disabled={isBusy || !preview || preview.validation_errors.length > 0} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:bg-slate-400" onClick={handleImport}>Import after clean preview</button>
            <button disabled={isBusy} className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:text-slate-400" onClick={() => handleDownload("export-xlsx")}>Export current data</button>
          </div>
          {!preview ? <p className="mt-4 rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-slate-500">No preview yet.</p> : <ResultPanel title="Import Preview" result={preview} />}
        </div>
      </section>

      {result ? <section className="mt-6 rounded-3xl border border-green-200 bg-green-50 p-6 shadow-sm"><ResultPanel title="Final import result" result={result} /></section> : null}

      <section className="mt-6 grid gap-6 lg:grid-cols-[0.9fr_1.1fr]">
        <BatchListPanel batches={batches} selectedBatchId={selectedBatch?.id} onSelect={selectBatch} onRefresh={() => loadBatches(selectedBatch?.id)} busy={isBusy} />
        <BatchDetailPanel
          batch={selectedBatch}
          rollbackResult={rollbackResult}
          busy={busy}
          onDownloadErrorReport={() => handleDownload("error-report")}
          onRollback={handleRollback}
        />
      </section>
    </main>
  );
}

function ResultPanel({ title, result }: { title: string; result: MasterDataImportResult }) {
  const reconciliation = result.reconciliation;
  return (
    <div className="mt-5">
      <h3 className="text-lg font-semibold text-slate-950">{title}</h3>
      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <ResultBox label={result.is_preview ? "Rows ready" : "Rows imported"} value={result.is_preview ? result.rows_ready : result.rows_imported} />
        <ResultBox label="Departments" value={`${result.departments_created} create / ${result.departments_updated} update`} />
        <ResultBox label="People" value={`${result.people_created} create / ${result.people_updated} update`} />
        <ResultBox label="Pages" value={`${result.pages_created} create / ${result.pages_updated} update`} />
        <ResultBox label="Programmes" value={`${n(result.programmes_created)} create / ${n(result.programmes_updated)} update`} />
        <ResultBox label="Fees" value={`${n(result.fee_structures_created)} create / ${n(result.fee_structures_updated)} update`} />
        <ResultBox label="Committees" value={`${n(result.committees_created)} create / ${n(result.committees_updated)} update`} />
        <ResultBox label="Facilities" value={`${n(result.facilities_created)} create / ${n(result.facilities_updated)} update`} />
        <ResultBox label="Document categories" value={`${n(result.document_categories_created)} create / ${n(result.document_categories_updated)} update`} />
        <ResultBox label="Documents" value={`${n(result.documents_created)} create / ${n(result.documents_updated)} update`} />
        <ResultBox label="Disclosure items" value={`${n(result.disclosure_items_created)} create / ${n(result.disclosure_items_updated)} update`} />
        <ResultBox label="Disclosure files" value={`${n(result.disclosure_documents_created)} create / ${n(result.disclosure_documents_updated)} update`} />
      </div>
      {reconciliation ? (
        <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-4 text-sm text-slate-700">
          <p className="font-semibold text-slate-950">Reconciliation</p>
          <p className="mt-1">Created records: {n(reconciliation.created_records)} · Updated records: {n(reconciliation.updated_records)} · Rollback-supported created records: {n(reconciliation.rollback_supported_created_records)}</p>
          {reconciliation.updates_are_not_rollback_reversible ? <p className="mt-2 text-amber-800">Updated records are reported here but cannot be reverted by the current rollback tool.</p> : null}
        </div>
      ) : null}
      {result.validation_errors.length ? <IssueList title="Validation errors" issues={result.validation_errors} tone="red" /> : null}
      {result.preview_rows.length ? (
        <div className="mt-4 overflow-x-auto rounded-2xl border border-slate-200 bg-white">
          <table className="min-w-full text-left text-xs">
            <thead className="bg-slate-50 uppercase tracking-wide text-slate-500"><tr><th className="px-3 py-3">Row</th><th className="px-3 py-3">Department</th><th className="px-3 py-3">Department action</th><th className="px-3 py-3">Employee</th><th className="px-3 py-3">Person action</th><th className="px-3 py-3">Extra columns</th></tr></thead>
            <tbody className="divide-y divide-slate-200">{result.preview_rows.map((row) => <tr key={`${row.row}-${row.department}-${row.employee}`}><td className="px-3 py-3">{row.row}</td><td className="px-3 py-3">{row.department}</td><td className="px-3 py-3">{row.department_action}</td><td className="px-3 py-3">{row.employee}</td><td className="px-3 py-3">{row.person_action}</td><td className="px-3 py-3">{row.extra_columns}</td></tr>)}</tbody>
          </table>
        </div>
      ) : null}
      {result.warnings.length ? <IssueList title="Warnings" issues={result.warnings} tone="amber" /> : null}
      {result.skipped_rows.length ? <IssueList title="Skipped rows" issues={result.skipped_rows} tone="red" /> : null}
    </div>
  );
}

function BatchListPanel({ batches, selectedBatchId, onSelect, onRefresh, busy }: { batches: MasterDataImportBatch[]; selectedBatchId?: string; onSelect: (id: string) => void; onRefresh: () => void; busy: boolean }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-slate-950">5. Saved import batches</h2>
          <p className="mt-1 text-sm text-slate-600">Review previous previews and committed imports for this institution.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" href="/dashboard/master-data/imports">Full history</Link>
          <button disabled={busy} className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:text-slate-400" onClick={onRefresh}>Refresh</button>
        </div>
      </div>
      <div className="mt-5 space-y-3">
        {batches.length ? batches.map((batch) => (
          <button key={batch.id} onClick={() => onSelect(batch.id)} className={`w-full rounded-2xl border p-4 text-left hover:border-blue-300 ${selectedBatchId === batch.id ? "border-blue-300 bg-blue-50" : "border-slate-200 bg-slate-50"}`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-sm font-semibold text-slate-950">{batch.original_filename || "Unnamed upload"}</p>
              <span className="rounded-full bg-white px-3 py-1 text-xs font-semibold uppercase text-slate-600">{batch.mode} · {batch.source_format}</span>
            </div>
            <p className="mt-1 text-xs text-slate-500">{formatDate(batch.created_at)} · {batch.actor_email || "Unknown user"}</p>
            <p className="mt-2 text-sm text-slate-700">Rows ready: {batch.rows_ready} · Imported: {batch.rows_imported} · Errors: {batch.validation_errors.length}</p>
          </button>
        )) : <p className="rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-slate-500">No import batches saved yet.</p>}
      </div>
    </div>
  );
}

function BatchDetailPanel({ batch, rollbackResult, busy, onDownloadErrorReport, onRollback }: { batch: MasterDataImportBatch | null; rollbackResult: MasterDataRollbackResult | null; busy: BusyAction; onDownloadErrorReport: () => void; onRollback: () => void }) {
  const rollback = rollbackResult ?? rollbackSummary(batch);
  const supported = rollbackSupportedCount(batch);
  const canRollback = Boolean(batch && batch.mode === "import" && !batch.dry_run && supported > 0 && rollback?.status !== "completed");

  if (!batch) {
    return <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm"><h2 className="text-xl font-semibold text-slate-950">6. Batch detail</h2><p className="mt-4 rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-slate-500">Select an import batch to review details.</p></div>;
  }

  const report = batch.report || {};
  const sheetCounters = report.sheet_counters || batch.sheet_counters || {};
  const modelCounters = report.model_action_counters || batch.model_action_counters || {};
  const reconciliation = report.reconciliation || batch.reconciliation || {};

  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-xl font-semibold text-slate-950">6. Batch detail</h2>
      <p className="mt-1 text-sm text-slate-600">{batch.original_filename || "Unnamed upload"}</p>
      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <ResultBox label="Mode" value={batch.mode} />
        <ResultBox label="Status" value={batch.status} />
        <ResultBox label="Uploaded" value={formatDate(batch.created_at)} />
        <ResultBox label="Rows ready" value={batch.rows_ready} />
        <ResultBox label="Rows imported" value={batch.rows_imported} />
        <ResultBox label="Validation errors" value={batch.validation_errors.length} />
      </div>

      <div className="mt-4 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-900">
        Rollback deletes only records created by this import batch. Updated records are not reverted. Records changed after import are skipped.
      </div>

      <div className="mt-5 flex flex-wrap gap-3">
        <button disabled={busy !== null} className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:text-slate-400" onClick={onDownloadErrorReport}>Download JSON error report</button>
        <button disabled={busy !== null || !canRollback} className="rounded-xl bg-red-700 px-4 py-2 text-sm font-semibold text-white hover:bg-red-800 disabled:bg-slate-400" onClick={onRollback}>{busy === "rollback" ? "Rolling back..." : `Rollback created records (${supported})`}</button>
      </div>

      {rollback ? (
        <div className="mt-4 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700">
          <p className="font-semibold text-slate-950">Rollback result: {rollback.status}</p>
          {rollback.reason ? <p className="mt-1">{rollback.reason}</p> : null}
          <p className="mt-1">Deleted {rollback.deleted_count}; skipped {rollback.skipped_count}; blocked {rollback.blocked_count}.</p>
        </div>
      ) : null}

      {Object.keys(sheetCounters).length ? <KeyValuePanel title="Sheet counters" values={sheetCounters} /> : null}
      {Object.keys(modelCounters).length ? <KeyValuePanel title="Model action counters" values={modelCounters} /> : null}
      {Object.keys(reconciliation).length ? <KeyValuePanel title="Reconciliation" values={reconciliation} /> : null}
      {batch.validation_errors.length ? <IssueList title="Validation errors" issues={batch.validation_errors} tone="red" /> : null}
      {batch.warnings.length ? <IssueList title="Warnings" issues={batch.warnings} tone="amber" /> : null}
      {batch.skipped_rows.length ? <IssueList title="Skipped rows" issues={batch.skipped_rows} tone="red" /> : null}
    </div>
  );
}

function KeyValuePanel({ title, values }: { title: string; values: Record<string, unknown> }) {
  return (
    <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-4">
      <p className="text-sm font-semibold text-slate-950">{title}</p>
      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        {Object.entries(values).map(([key, value]) => (
          <p key={key} className="rounded-xl bg-slate-50 px-3 py-2 text-xs text-slate-700"><span className="font-semibold text-slate-900">{key}</span>: {String(value)}</p>
        ))}
      </div>
    </div>
  );
}

function IssueList({ title, issues, tone }: { title: string; issues: MasterDataIssue[]; tone: "red" | "amber" }) {
  const classes = tone === "red" ? "border-red-200 bg-red-50 text-red-900" : "border-amber-200 bg-amber-50 text-amber-900";
  return (
    <div className="mt-4 space-y-2">
      <p className="text-sm font-semibold text-slate-950">{title}</p>
      {issues.slice(0, 20).map((issue, index) => <p key={`${issueLocation(issue)}-${issue.reason}-${index}`} className={`rounded-2xl border p-3 text-sm ${classes}`}><span className="font-semibold">{issueLocation(issue)}:</span> {issue.reason}</p>)}
      {issues.length > 20 ? <p className="text-sm text-slate-500">Showing first 20 of {issues.length}. Download the JSON error report for the full list.</p> : null}
    </div>
  );
}

function ResultBox({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className="mt-2 text-lg font-bold text-slate-950">{value}</p>
    </div>
  );
}
