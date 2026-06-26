"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../../lib/api-client";
import {
  fetchAcademicWebsiteFeatureCatalog,
  generateAcademicWebsiteFeatures,
  type AcademicWebsiteFeature,
  type AcademicWebsiteFeatureCatalog,
  type AcademicWebsiteFeatureGenerationResult,
} from "../../../../lib/website-admin";

const DEFAULT_SELECTED = [
  "about_institution",
  "authorities",
  "schools_departments_centres",
  "academic_programmes",
  "academic_calendar",
  "admission_information",
  "examination_information",
  "research_development_cell",
  "student_grievance",
  "anti_ragging",
  "ugc_public_self_disclosure",
  "iqac",
  "rti",
  "notice_board",
  "gallery",
  "contact_directory",
  "site_search",
  "accessibility_language",
];

function countValues(values: Record<string, number> | undefined): number {
  if (!values) return 0;
  return Object.values(values).reduce((total, value) => total + value, 0);
}

function dataSourceLabel(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function featureTone(feature: AcademicWebsiteFeature): string {
  if (feature.required_by.includes("UGC")) return "border-blue-200 bg-blue-50";
  if (feature.required_by.includes("GIGW")) return "border-emerald-200 bg-emerald-50";
  if (feature.data_source.includes("master_data")) return "border-violet-200 bg-violet-50";
  return "border-slate-200 bg-white";
}

export function AcademicFeatureLibraryClient() {
  const [catalog, setCatalog] = useState<AcademicWebsiteFeatureCatalog | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set(DEFAULT_SELECTED));
  const [publishPages, setPublishPages] = useState(false);
  const [createNavigation, setCreateNavigation] = useState(true);
  const [createHomepageSections, setCreateHomepageSections] = useState(true);
  const [forceUpdateExisting, setForceUpdateExisting] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [result, setResult] = useState<AcademicWebsiteFeatureGenerationResult | null>(null);

  async function loadCatalog() {
    setLoading(true);
    setError("");
    try {
      const payload = await fetchAcademicWebsiteFeatureCatalog();
      setCatalog(payload);
      const existing = new Set<string>();
      for (const group of payload.groups) {
        for (const feature of group.features) {
          if (feature.existing?.has_page) existing.add(feature.key);
        }
      }
      setSelected((current) => new Set([...Array.from(current), ...Array.from(existing)]));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load the academic feature library.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadCatalog();
  }, []);

  const selectedFeatures = useMemo(() => {
    const all = catalog?.groups.flatMap((group) => group.features) ?? [];
    return all.filter((feature) => selected.has(feature.key));
  }, [catalog, selected]);

  function toggleFeature(key: string) {
    const next = new Set(selected);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    setSelected(next);
    setResult(null);
    setMessage("");
  }

  function selectGroup(keys: string[], checked: boolean) {
    const next = new Set(selected);
    keys.forEach((key) => (checked ? next.add(key) : next.delete(key)));
    setSelected(next);
    setResult(null);
    setMessage("");
  }

  function selectComplianceDefaults() {
    const next = new Set(selected);
    for (const group of catalog?.groups ?? []) {
      for (const feature of group.features) {
        if (feature.required_by.includes("UGC") || feature.required_by.includes("GIGW")) next.add(feature.key);
      }
    }
    setSelected(next);
    setResult(null);
    setMessage("UGC/GIGW-linked features selected. Review the list before generation.");
  }

  async function runGenerate(dryRun: boolean) {
    if (!selected.size) {
      setError("Select at least one feature.");
      return;
    }
    setSaving(true);
    setError("");
    setMessage("");
    try {
      const payload = await generateAcademicWebsiteFeatures({
        feature_keys: Array.from(selected),
        publish_pages: publishPages,
        create_navigation: createNavigation,
        create_homepage_sections: createHomepageSections,
        force_update_existing: forceUpdateExisting,
        dry_run: dryRun,
      });
      setResult(payload);
      setMessage(dryRun ? "Dry run completed. No records were changed." : "Selected academic features generated. Review draft pages before publishing.");
      if (!dryRun) await loadCatalog();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Feature generation failed.");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return <main className="mx-auto max-w-7xl px-6 py-8"><div className="rounded-3xl bg-white p-8 text-sm text-slate-600 shadow-sm ring-1 ring-slate-200">Loading academic feature library...</div></main>;
  }

  return (
    <main className="mx-auto max-w-7xl space-y-8 px-6 py-8">
      <section className="overflow-hidden rounded-3xl bg-gradient-to-br from-slate-950 via-indigo-950 to-blue-900 p-8 text-white shadow-2xl">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-[0.3em] text-blue-200">Website Setup</p>
            <h1 className="mt-3 text-3xl font-bold md:text-4xl">Choose academic website features</h1>
            <p className="mt-3 max-w-3xl text-sm leading-6 text-blue-100">
              Select the features required by the institution. The software will create professional coded pages, menu entries, and selected homepage sections. Admins can then edit normal form fields instead of writing JSON.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link href="/dashboard/website/pages" className="rounded-full border border-white/30 px-5 py-2 text-sm font-semibold text-white transition hover:bg-white/10">Edit pages</Link>
            <Link href="/dashboard/master-data" className="rounded-full border border-white/30 px-5 py-2 text-sm font-semibold text-white transition hover:bg-white/10">Upload master data</Link>
            <Link href="/dashboard/website" className="rounded-full border border-white/30 px-5 py-2 text-sm font-semibold text-white transition hover:bg-white/10">Website builder</Link>
          </div>
        </div>
        <div className="mt-8 grid gap-4 md:grid-cols-4">
          <div className="rounded-2xl bg-white/10 p-4 ring-1 ring-white/20"><p className="text-sm text-blue-100">Feature groups</p><p className="mt-2 text-3xl font-bold">{catalog?.summary.groups ?? 0}</p></div>
          <div className="rounded-2xl bg-white/10 p-4 ring-1 ring-white/20"><p className="text-sm text-blue-100">Total features</p><p className="mt-2 text-3xl font-bold">{catalog?.summary.features ?? 0}</p></div>
          <div className="rounded-2xl bg-white/10 p-4 ring-1 ring-white/20"><p className="text-sm text-blue-100">UGC linked</p><p className="mt-2 text-3xl font-bold">{catalog?.summary.ugc_marked_features ?? 0}</p></div>
          <div className="rounded-2xl bg-white/10 p-4 ring-1 ring-white/20"><p className="text-sm text-blue-100">Selected</p><p className="mt-2 text-3xl font-bold">{selected.size}</p></div>
        </div>
      </section>

      <section className="rounded-3xl border border-amber-200 bg-amber-50 p-6 text-sm leading-6 text-amber-900">
        <strong>Operating rule:</strong> this page is the master admin's practical setup wizard. Select features first, generate pages and menus, then edit each page through professional form fields. JSON should remain an advanced-only tool.
      </section>

      {error ? <p className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</p> : null}
      {message ? <p className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-700">{message}</p> : null}

      <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <h2 className="text-xl font-bold text-slate-950">Generation controls</h2>
            <p className="mt-1 text-sm text-slate-500">Generate draft pages first. Publish only after content is verified by the institution.</p>
          </div>
          <div className="flex flex-wrap gap-3">
            <button onClick={selectComplianceDefaults} className="rounded-full border border-blue-200 px-4 py-2 text-sm font-semibold text-blue-700 hover:bg-blue-50">Select UGC/GIGW essentials</button>
            <button disabled={saving} onClick={() => void runGenerate(true)} className="rounded-full border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60">Dry run</button>
            <button disabled={saving} onClick={() => void runGenerate(false)} className="rounded-full bg-blue-700 px-5 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60">Generate selected features</button>
          </div>
        </div>
        <div className="mt-5 grid gap-4 md:grid-cols-4">
          <label className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm font-medium text-slate-700"><input type="checkbox" checked={createNavigation} onChange={(event) => setCreateNavigation(event.target.checked)} /> Create menu links</label>
          <label className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm font-medium text-slate-700"><input type="checkbox" checked={createHomepageSections} onChange={(event) => setCreateHomepageSections(event.target.checked)} /> Create homepage sections</label>
          <label className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm font-medium text-slate-700"><input type="checkbox" checked={forceUpdateExisting} onChange={(event) => setForceUpdateExisting(event.target.checked)} /> Update existing generated pages</label>
          <label className="flex items-center gap-2 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm font-medium text-red-700"><input type="checkbox" checked={publishPages} onChange={(event) => setPublishPages(event.target.checked)} /> Publish immediately</label>
        </div>
        <div className="mt-5 rounded-2xl bg-slate-50 p-4 text-sm text-slate-600">
          Selected preview: {selectedFeatures.slice(0, 12).map((feature) => feature.name).join(", ")}{selectedFeatures.length > 12 ? `, and ${selectedFeatures.length - 12} more` : ""}.
        </div>
      </section>

      <section className="space-y-6">
        {catalog?.groups.map((group) => {
          const keys = group.features.map((feature) => feature.key);
          const groupSelected = keys.every((key) => selected.has(key));
          return (
            <article key={group.key} className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
              <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                <div>
                  <h2 className="text-xl font-bold text-slate-950">{group.title}</h2>
                  <p className="mt-1 text-sm leading-6 text-slate-500">{group.description}</p>
                </div>
                <label className="flex items-center gap-2 rounded-full bg-slate-100 px-4 py-2 text-sm font-semibold text-slate-700">
                  <input type="checkbox" checked={groupSelected} onChange={(event) => selectGroup(keys, event.target.checked)} /> Select group
                </label>
              </div>
              <div className="mt-5 grid gap-4 lg:grid-cols-2">
                {group.features.map((feature) => (
                  <label key={feature.key} className={`block rounded-2xl border p-4 transition hover:-translate-y-0.5 hover:shadow-md ${featureTone(feature)}`}>
                    <div className="flex items-start gap-3">
                      <input className="mt-1" type="checkbox" checked={selected.has(feature.key)} onChange={() => toggleFeature(feature.key)} />
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="font-semibold text-slate-950">{feature.name}</h3>
                          {feature.required_by.map((tag) => <span key={tag} className="rounded-full bg-white px-2 py-1 text-[11px] font-semibold text-blue-700 ring-1 ring-blue-100">{tag}</span>)}
                          {feature.existing?.has_page ? <span className="rounded-full bg-emerald-100 px-2 py-1 text-[11px] font-semibold text-emerald-700">Page exists</span> : null}
                        </div>
                        <p className="mt-1 text-sm leading-6 text-slate-600">{feature.description}</p>
                        <div className="mt-3 flex flex-wrap gap-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                          <span className="rounded-full bg-white px-2 py-1 ring-1 ring-slate-200">{feature.page_type_key}</span>
                          <span className="rounded-full bg-white px-2 py-1 ring-1 ring-slate-200">{dataSourceLabel(feature.data_source)}</span>
                          <span className="rounded-full bg-white px-2 py-1 ring-1 ring-slate-200">Owner: {feature.owner_hint}</span>
                        </div>
                      </div>
                    </div>
                  </label>
                ))}
              </div>
            </article>
          );
        })}
      </section>

      {result ? (
        <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
          <h2 className="text-xl font-bold text-slate-950">Generation result</h2>
          <div className="mt-4 grid gap-4 md:grid-cols-3">
            <div className="rounded-2xl bg-emerald-50 p-4 text-emerald-800"><p className="text-sm font-semibold">Created</p><p className="mt-2 text-3xl font-bold">{countValues(result.created)}</p></div>
            <div className="rounded-2xl bg-blue-50 p-4 text-blue-800"><p className="text-sm font-semibold">Updated</p><p className="mt-2 text-3xl font-bold">{countValues(result.updated)}</p></div>
            <div className="rounded-2xl bg-slate-50 p-4 text-slate-800"><p className="text-sm font-semibold">Skipped</p><p className="mt-2 text-3xl font-bold">{countValues(result.skipped)}</p></div>
          </div>
          <pre className="mt-5 max-h-96 overflow-auto rounded-2xl bg-slate-950 p-4 text-xs text-slate-100">{JSON.stringify(result, null, 2)}</pre>
        </section>
      ) : null}
    </main>
  );
}
