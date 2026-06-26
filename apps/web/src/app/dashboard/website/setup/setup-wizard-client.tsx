"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../../lib/api-client";
import {
  applyWebsiteSetupWizard,
  fetchWebsiteSetupWizard,
  previewWebsiteSetupWizard,
  type AcademicWebsiteFeature,
  type WebsiteSetupWizardApplyResult,
  type WebsiteSetupWizardCatalog,
  type WebsiteSetupWizardPayload,
  type WebsiteSetupWizardPlan,
} from "../../../../lib/website-admin";

const STEP_TITLES = ["Identity", "Design", "Features", "Homepage", "Options", "Preview", "Apply"];
const SETUP_DRAFT_KEY = "hei.website_setup_draft.v2";

type WebsiteSetupDraft = {
  wizardPresetKey?: string;
  designPresetKey?: string;
  starterMode?: "blank" | "sample";
  demoBlueprintKey?: string;
  siteTitle?: string;
  tagline?: string;
  defaultLanguage?: string;
  enabledLanguages?: string;
  institutionType?: string;
  primaryEmail?: string;
  primaryPhone?: string;
  city?: string;
  stateName?: string;
  address?: string;
  selectedFeatures?: string[];
  selectedSections?: string[];
  applyDesignPreset?: boolean;
  createNavigation?: boolean;
  createHomepageSections?: boolean;
  forceUpdateExisting?: boolean;
  publishPages?: boolean;
  deactivateUnselectedSections?: boolean;
  activeStep?: number;
  savedAt?: string;
};

function readSetupDraft(): WebsiteSetupDraft | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(SETUP_DRAFT_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as WebsiteSetupDraft;
    return parsed && typeof parsed === "object" ? parsed : null;
  } catch {
    return null;
  }
}

function writeSetupDraft(draft: WebsiteSetupDraft): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(SETUP_DRAFT_KEY, JSON.stringify({ ...draft, savedAt: new Date().toISOString() }));
}

function clearSetupDraft(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(SETUP_DRAFT_KEY);
}

function asLabel(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function unique(values: string[]): string[] {
  const result: string[] = [];
  values.forEach((value) => {
    if (value && !result.includes(value)) result.push(value);
  });
  return result;
}

function countRecords(values: Record<string, number> | undefined): number {
  return Object.values(values ?? {}).reduce((total, value) => total + value, 0);
}

function featureTone(feature: AcademicWebsiteFeature): string {
  if (feature.required_by.includes("UGC")) return "border-blue-200 bg-blue-50";
  if (feature.required_by.includes("GIGW")) return "border-emerald-200 bg-emerald-50";
  if (feature.data_source.includes("master")) return "border-violet-200 bg-violet-50";
  return "border-slate-200 bg-white";
}

export function WebsiteSetupWizardClient() {
  const [catalog, setCatalog] = useState<WebsiteSetupWizardCatalog | null>(null);
  const [activeStep, setActiveStep] = useState(0);
  const [wizardPresetKey, setWizardPresetKey] = useState("");
  const [designPresetKey, setDesignPresetKey] = useState("");
  const [starterMode, setStarterMode] = useState<"blank" | "sample">("sample");
  const [demoBlueprintKey, setDemoBlueprintKey] = useState("");
  const [siteTitle, setSiteTitle] = useState("");
  const [tagline, setTagline] = useState("");
  const [defaultLanguage, setDefaultLanguage] = useState("en");
  const [enabledLanguages, setEnabledLanguages] = useState("en, hi");
  const [institutionType, setInstitutionType] = useState("");
  const [primaryEmail, setPrimaryEmail] = useState("");
  const [primaryPhone, setPrimaryPhone] = useState("");
  const [city, setCity] = useState("");
  const [stateName, setStateName] = useState("");
  const [address, setAddress] = useState("");
  const [selectedFeatures, setSelectedFeatures] = useState<Set<string>>(new Set());
  const [selectedSections, setSelectedSections] = useState<Set<string>>(new Set());
  const [applyDesignPreset, setApplyDesignPreset] = useState(true);
  const [createNavigation, setCreateNavigation] = useState(true);
  const [createHomepageSections, setCreateHomepageSections] = useState(true);
  const [forceUpdateExisting, setForceUpdateExisting] = useState(false);
  const [publishPages, setPublishPages] = useState(false);
  const [deactivateUnselectedSections, setDeactivateUnselectedSections] = useState(false);
  const [plan, setPlan] = useState<WebsiteSetupWizardPlan | null>(null);
  const [result, setResult] = useState<WebsiteSetupWizardApplyResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [draftRestored, setDraftRestored] = useState(false);

  async function loadCatalog() {
    setLoading(true);
    setError("");
    try {
      const payload = await fetchWebsiteSetupWizard();
      setCatalog(payload);
      const preset = payload.wizard_presets[0];
      const availableDesignPresetKeys = new Set(payload.design_presets.map((item) => item.key));
      const currentDesignPresetKey = payload.current_config.default_template_key;
      const safeDesignPresetKey = availableDesignPresetKeys.has(currentDesignPresetKey) ? currentDesignPresetKey : preset.design_preset_key;
      setWizardPresetKey(preset.key);
      setDesignPresetKey(safeDesignPresetKey);
      setStarterMode("sample");
      setDemoBlueprintKey(payload.recommended_demo_blueprint?.key || payload.demo_blueprints[0]?.key || "");
      setSiteTitle(payload.current_config.site_title || payload.tenant.name);
      setTagline(payload.current_config.tagline || payload.tenant.short_name || "");
      setDefaultLanguage(payload.current_config.default_language || preset.default_language || "en");
      setEnabledLanguages((payload.current_config.enabled_languages?.length ? payload.current_config.enabled_languages : preset.languages).join(", "));
      setInstitutionType(payload.tenant.institution_type || preset.institution_type);
      setPrimaryEmail(payload.tenant.primary_email || "");
      setPrimaryPhone(payload.tenant.primary_phone || "");
      setCity(payload.tenant.city || "");
      setStateName(payload.tenant.state || "");
      setAddress(payload.tenant.address || "");
      setSelectedFeatures(new Set(preset.feature_keys));
      setSelectedSections(new Set(preset.homepage_section_keys));

      const savedDraft = readSetupDraft();
      if (savedDraft) {
        if (savedDraft.wizardPresetKey) setWizardPresetKey(savedDraft.wizardPresetKey);
        if (savedDraft.designPresetKey) setDesignPresetKey(savedDraft.designPresetKey);
        if (savedDraft.starterMode === "blank" || savedDraft.starterMode === "sample") setStarterMode(savedDraft.starterMode);
        if (savedDraft.demoBlueprintKey) setDemoBlueprintKey(savedDraft.demoBlueprintKey);
        if (typeof savedDraft.siteTitle === "string") setSiteTitle(savedDraft.siteTitle);
        if (typeof savedDraft.tagline === "string") setTagline(savedDraft.tagline);
        if (typeof savedDraft.defaultLanguage === "string") setDefaultLanguage(savedDraft.defaultLanguage);
        if (typeof savedDraft.enabledLanguages === "string") setEnabledLanguages(savedDraft.enabledLanguages);
        if (typeof savedDraft.institutionType === "string") setInstitutionType(savedDraft.institutionType);
        if (typeof savedDraft.primaryEmail === "string") setPrimaryEmail(savedDraft.primaryEmail);
        if (typeof savedDraft.primaryPhone === "string") setPrimaryPhone(savedDraft.primaryPhone);
        if (typeof savedDraft.city === "string") setCity(savedDraft.city);
        if (typeof savedDraft.stateName === "string") setStateName(savedDraft.stateName);
        if (typeof savedDraft.address === "string") setAddress(savedDraft.address);
        if (Array.isArray(savedDraft.selectedFeatures)) setSelectedFeatures(new Set(savedDraft.selectedFeatures));
        if (Array.isArray(savedDraft.selectedSections)) setSelectedSections(new Set(savedDraft.selectedSections));
        if (typeof savedDraft.applyDesignPreset === "boolean") setApplyDesignPreset(savedDraft.applyDesignPreset);
        if (typeof savedDraft.createNavigation === "boolean") setCreateNavigation(savedDraft.createNavigation);
        if (typeof savedDraft.createHomepageSections === "boolean") setCreateHomepageSections(savedDraft.createHomepageSections);
        if (typeof savedDraft.forceUpdateExisting === "boolean") setForceUpdateExisting(savedDraft.forceUpdateExisting);
        if (typeof savedDraft.publishPages === "boolean") setPublishPages(savedDraft.publishPages);
        if (typeof savedDraft.deactivateUnselectedSections === "boolean") setDeactivateUnselectedSections(savedDraft.deactivateUnselectedSections);
        if (typeof savedDraft.activeStep === "number") setActiveStep(Math.min(Math.max(savedDraft.activeStep, 0), 6));
        setDraftRestored(true);
        setMessage("Your previous website setup draft was restored. Continue from where you stopped, or clear the draft below.");
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load the website setup wizard.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadCatalog();
  }, []);

  useEffect(() => {
    if (loading || !catalog) return;
    writeSetupDraft({
      wizardPresetKey,
      designPresetKey,
      starterMode,
      demoBlueprintKey,
      siteTitle,
      tagline,
      defaultLanguage,
      enabledLanguages,
      institutionType,
      primaryEmail,
      primaryPhone,
      city,
      stateName,
      address,
      selectedFeatures: Array.from(selectedFeatures),
      selectedSections: Array.from(selectedSections),
      applyDesignPreset,
      createNavigation,
      createHomepageSections,
      forceUpdateExisting,
      publishPages,
      deactivateUnselectedSections,
      activeStep,
    });
  }, [activeStep, address, applyDesignPreset, catalog, city, createHomepageSections, createNavigation, deactivateUnselectedSections, defaultLanguage, demoBlueprintKey, designPresetKey, enabledLanguages, forceUpdateExisting, institutionType, loading, primaryEmail, primaryPhone, publishPages, selectedFeatures, selectedSections, siteTitle, starterMode, stateName, tagline, wizardPresetKey]);

  const allFeatures = useMemo(() => catalog?.academic_feature_catalog.groups.flatMap((group) => group.features) ?? [], [catalog]);
  const languages = useMemo(() => unique(enabledLanguages.split(",").map((item) => item.trim().toLowerCase()).filter(Boolean)), [enabledLanguages]);
  const selectedDesignPreset = useMemo(() => catalog?.design_presets.find((preset) => preset.key === designPresetKey) ?? null, [catalog, designPresetKey]);
  const validationErrors = useMemo(() => {
    const errors: string[] = [];
    if (!siteTitle.trim()) errors.push("Website title is required before preview or apply.");
    if (!wizardPresetKey) errors.push("Select a website preset.");
    if (!designPresetKey) errors.push("Select a design preset.");
    if (!languages.length) errors.push("Add at least one language, for example en or en, hi.");
    if (defaultLanguage && languages.length && !languages.includes(defaultLanguage.trim().toLowerCase())) errors.push("Default language must be included in the language list.");
    if (!selectedFeatures.size) errors.push("Select at least one public website feature.");
    if (starterMode === "sample" && !demoBlueprintKey) errors.push("Select a complete sample website blueprint.");
    return errors;
  }, [defaultLanguage, demoBlueprintKey, designPresetKey, languages, selectedFeatures.size, siteTitle, starterMode, wizardPresetKey]);
  const canPreviewOrApply = validationErrors.length === 0 && !working;

  function buildPayload(): WebsiteSetupWizardPayload {
    return {
      wizard_preset_key: wizardPresetKey,
      design_preset_key: designPresetKey,
      institution_type: institutionType,
      site_title: siteTitle,
      tagline,
      default_language: defaultLanguage,
      enabled_languages: languages,
      primary_email: primaryEmail,
      primary_phone: primaryPhone,
      city,
      state: stateName,
      address,
      feature_keys: Array.from(selectedFeatures),
      homepage_section_keys: Array.from(selectedSections),
      apply_design_preset: applyDesignPreset,
      create_navigation: createNavigation,
      create_homepage_sections: createHomepageSections,
      force_update_existing: forceUpdateExisting,
      publish_pages: publishPages,
      deactivate_unselected_homepage_sections: deactivateUnselectedSections,
      enable_language_switch: languages.length > 1,
      enable_search: true,
      enable_accessibility_toolbar: true,
      enable_notice_ticker: true,
      enable_breadcrumbs: true,
      starter_mode: starterMode,
      demo_blueprint_key: demoBlueprintKey,
      mark_active: true,
    };
  }

  function applyPreset(key: string) {
    const preset = catalog?.wizard_presets.find((item) => item.key === key);
    if (!preset) return;
    setWizardPresetKey(preset.key);
    setDesignPresetKey(preset.design_preset_key);
    setInstitutionType(preset.institution_type);
    setDefaultLanguage(preset.default_language);
    setEnabledLanguages(preset.languages.join(", "));
    setSelectedFeatures(new Set(preset.feature_keys));
    setSelectedSections(new Set(preset.homepage_section_keys));
    if (catalog?.recommended_demo_blueprint?.key) setDemoBlueprintKey(catalog.recommended_demo_blueprint.key);
    setPlan(null);
    setResult(null);
    setMessage(`${preset.name} selected. You can still add or remove features before generation.`);
  }

  function toggleFeature(key: string) {
    const next = new Set(selectedFeatures);
    next.has(key) ? next.delete(key) : next.add(key);
    setSelectedFeatures(next);
    setPlan(null);
  }

  function toggleFeatureGroup(keys: string[], checked: boolean) {
    const next = new Set(selectedFeatures);
    keys.forEach((key) => (checked ? next.add(key) : next.delete(key)));
    setSelectedFeatures(next);
    setPlan(null);
  }

  function toggleSection(key: string) {
    const next = new Set(selectedSections);
    next.has(key) ? next.delete(key) : next.add(key);
    setSelectedSections(next);
    setPlan(null);
  }

  function selectComplianceFeatures() {
    const next = new Set(selectedFeatures);
    allFeatures.forEach((feature) => {
      if (feature.required_by.includes("UGC") || feature.required_by.includes("GIGW")) next.add(feature.key);
    });
    setSelectedFeatures(next);
    setPlan(null);
    setMessage("UGC/GIGW-linked features have been selected. Review before applying.");
  }

  async function runPreview() {
    if (validationErrors.length) {
      setError(validationErrors.join(" "));
      return;
    }
    setWorking(true);
    setError("");
    setMessage("");
    try {
      const payload = await previewWebsiteSetupWizard(buildPayload());
      setPlan(payload);
      setActiveStep(5);
      setMessage("Preview ready.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not generate setup preview.");
    } finally {
      setWorking(false);
    }
  }

  async function runApply() {
    if (validationErrors.length) {
      setError(validationErrors.join(" "));
      return;
    }
    if (!plan) {
      setError("Generate and review the preview before applying website setup.");
      setActiveStep(5);
      return;
    }
    setWorking(true);
    setError("");
    setMessage("");
    try {
      const payload = await applyWebsiteSetupWizard(buildPayload());
      setResult(payload);
      setActiveStep(6);
      clearSetupDraft();
      setDraftRestored(false);
      setMessage(starterMode === "sample" ? "Complete sample website applied and saved. You can continue editing from the dashboard." : "Website setup applied and saved. You can continue editing from the dashboard.");
      await loadCatalog();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not apply website setup.");
    } finally {
      setWorking(false);
    }
  }

  if (loading) {
    return <main className="mx-auto max-w-7xl px-6 py-8"><div className="rounded-3xl bg-white p-8 text-sm text-slate-600 shadow-sm ring-1 ring-slate-200">Loading website setup...</div></main>;
  }

  if (!catalog) {
    return <main className="mx-auto max-w-4xl px-6 py-8"><div className="rounded-3xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">{error || "Wizard data could not be loaded."}</div></main>;
  }

  return (
    <main className="mx-auto max-w-7xl space-y-8 px-6 py-8">
      <section className="overflow-hidden rounded-3xl bg-gradient-to-br from-slate-950 via-blue-950 to-indigo-900 p-8 text-white shadow-2xl">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-[0.3em] text-blue-200">Guided website setup</p>
            <h1 className="mt-3 text-3xl font-bold md:text-4xl">Build the university website without JSON</h1>
            <p className="mt-3 max-w-3xl text-sm leading-6 text-blue-100">
              Select a sample website or build from a blank structure, then apply it to the institution.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link href="/dashboard" className="rounded-full border border-white/30 px-5 py-2 text-sm font-semibold text-white hover:bg-white/10">Dashboard</Link>
            <Link href="/dashboard/website" className="rounded-full border border-white/30 px-5 py-2 text-sm font-semibold text-white hover:bg-white/10">Continue website</Link>
            <Link href="/dashboard/website/features" className="rounded-full border border-white/30 px-5 py-2 text-sm font-semibold text-white hover:bg-white/10">Feature library</Link>
            <Link href="/dashboard/website/pages" className="rounded-full border border-white/30 px-5 py-2 text-sm font-semibold text-white hover:bg-white/10">Edit pages</Link>
            <Link href={`/${catalog.tenant.slug}`} className="rounded-full bg-white px-5 py-2 text-sm font-semibold text-slate-950 hover:bg-blue-50">Public preview</Link>
          </div>
        </div>
        <div className="mt-8 grid gap-3 md:grid-cols-7">
          {STEP_TITLES.map((title, index) => (
            <button key={title} onClick={() => setActiveStep(index)} className={`rounded-2xl px-3 py-3 text-left text-xs font-semibold ring-1 ring-white/20 ${activeStep === index ? "bg-white text-slate-950" : "bg-white/10 text-blue-100 hover:bg-white/15"}`}>
              {title}
            </button>
          ))}
        </div>
      </section>

      {error ? <p className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</p> : null}
      {message ? <p className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-700">{message}</p> : null}
      {draftRestored ? (
        <div className="flex flex-col gap-3 rounded-2xl border border-blue-200 bg-blue-50 p-4 text-sm text-blue-900 sm:flex-row sm:items-center sm:justify-between">
          <p>Your current setup is being saved in this browser until you apply it.</p>
          <button className="rounded-xl border border-blue-300 bg-white px-3 py-2 text-sm font-semibold text-blue-800 hover:bg-blue-100" type="button" onClick={() => { clearSetupDraft(); setDraftRestored(false); setMessage("Saved setup draft cleared. Current form values remain on screen."); }}>Clear saved draft</button>
        </div>
      ) : null}

      <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        {activeStep === 0 ? (
          <div className="space-y-6">
            <div>
              <h2 className="text-xl font-bold text-slate-950">Institution identity</h2>
              <p className="mt-1 text-sm text-slate-500">Choose the starting structure and confirm the institution identity.</p>
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              {catalog.starter_modes.map((mode) => (
                <button
                  key={mode.key}
                  onClick={() => { setStarterMode(mode.key === "sample" ? "sample" : "blank"); setPlan(null); setResult(null); }}
                  className={`rounded-3xl border p-5 text-left transition ${starterMode === mode.key ? "border-blue-500 bg-blue-50 ring-2 ring-blue-100" : "border-slate-200 bg-white hover:border-blue-300"}`}
                >
                  <div className="flex items-start justify-between gap-4">
                    <h3 className="font-bold text-slate-950">{mode.name}</h3>
                    {mode.recommended ? <span className="rounded-full bg-blue-100 px-3 py-1 text-xs font-semibold text-blue-800">Recommended</span> : null}
                  </div>
                  <p className="mt-2 text-sm leading-6 text-slate-600">{mode.description}</p>
                </button>
              ))}
            </div>
            {starterMode === "sample" ? (
              <div className="rounded-3xl border border-emerald-200 bg-emerald-50 p-5">
                <label className="block text-sm font-semibold text-emerald-950">Complete sample website blueprint
                  <select value={demoBlueprintKey} onChange={(e) => { setDemoBlueprintKey(e.target.value); setPlan(null); setResult(null); }} className="mt-2 w-full rounded-2xl border border-emerald-200 bg-white px-4 py-3 font-normal text-slate-900">
                    {catalog.demo_blueprints.map((blueprint) => <option key={blueprint.key} value={blueprint.key}>{blueprint.label}</option>)}
                  </select>
                </label>
              </div>
            ) : null}
            <div className="grid gap-4 md:grid-cols-2">
              <label className="text-sm font-semibold text-slate-700">Website title<input value={siteTitle} onChange={(e) => setSiteTitle(e.target.value)} className="mt-2 w-full rounded-2xl border border-slate-300 px-4 py-3 font-normal" /></label>
              <label className="text-sm font-semibold text-slate-700">Tagline<input value={tagline} onChange={(e) => setTagline(e.target.value)} className="mt-2 w-full rounded-2xl border border-slate-300 px-4 py-3 font-normal" /></label>
              <label className="text-sm font-semibold text-slate-700">Institution type<input value={institutionType} onChange={(e) => setInstitutionType(e.target.value)} className="mt-2 w-full rounded-2xl border border-slate-300 px-4 py-3 font-normal" /></label>
              <label className="text-sm font-semibold text-slate-700">Official email<input value={primaryEmail} onChange={(e) => setPrimaryEmail(e.target.value)} className="mt-2 w-full rounded-2xl border border-slate-300 px-4 py-3 font-normal" /></label>
              <label className="text-sm font-semibold text-slate-700">Phone<input value={primaryPhone} onChange={(e) => setPrimaryPhone(e.target.value)} className="mt-2 w-full rounded-2xl border border-slate-300 px-4 py-3 font-normal" /></label>
              <label className="text-sm font-semibold text-slate-700">City<input value={city} onChange={(e) => setCity(e.target.value)} className="mt-2 w-full rounded-2xl border border-slate-300 px-4 py-3 font-normal" /></label>
              <label className="text-sm font-semibold text-slate-700">State<input value={stateName} onChange={(e) => setStateName(e.target.value)} className="mt-2 w-full rounded-2xl border border-slate-300 px-4 py-3 font-normal" /></label>
              <label className="text-sm font-semibold text-slate-700">Languages<input value={enabledLanguages} onChange={(e) => setEnabledLanguages(e.target.value)} className="mt-2 w-full rounded-2xl border border-slate-300 px-4 py-3 font-normal" /><span className="mt-1 block text-xs font-normal text-slate-500">Example: en, hi</span></label>
              <label className="md:col-span-2 text-sm font-semibold text-slate-700">Address<textarea value={address} onChange={(e) => setAddress(e.target.value)} rows={3} className="mt-2 w-full rounded-2xl border border-slate-300 px-4 py-3 font-normal" /></label>
            </div>
          </div>
        ) : null}

        {activeStep === 1 ? (
          <div className="space-y-6">
            <div>
              <h2 className="text-xl font-bold text-slate-950">Choose a professional website preset</h2>
              <p className="mt-1 text-sm text-slate-500">Choose the visual and content structure for the website.</p>
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              {catalog.wizard_presets.map((preset) => (
                <button key={preset.key} onClick={() => applyPreset(preset.key)} className={`rounded-3xl border p-5 text-left transition ${wizardPresetKey === preset.key ? "border-blue-500 bg-blue-50 ring-2 ring-blue-100" : "border-slate-200 bg-white hover:border-blue-300"}`}>
                  <div className="flex items-start justify-between gap-4">
                    <div>
                      <h3 className="font-bold text-slate-950">{preset.name}</h3>
                      <p className="mt-1 text-xs font-semibold uppercase tracking-wide text-blue-700">{preset.audience}</p>
                    </div>
                    <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">{preset.feature_count} features</span>
                  </div>
                  <p className="mt-3 text-sm leading-6 text-slate-600">{preset.description}</p>
                  <p className="mt-3 text-xs text-slate-500">Design preset: {preset.design_preset_key} · Languages: {preset.languages.join(", ")}</p>
                </button>
              ))}
            </div>
            <label className="block text-sm font-semibold text-slate-700">Design preset
              <select value={designPresetKey} onChange={(e) => { setDesignPresetKey(e.target.value); setPlan(null); setResult(null); }} className="mt-2 w-full max-w-md rounded-2xl border border-slate-300 px-4 py-3 font-normal">
                {catalog.design_presets.map((preset) => <option key={preset.key} value={preset.key}>{preset.name}</option>)}
              </select>
            </label>
          </div>
        ) : null}

        {activeStep === 2 ? (
          <div className="space-y-6">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
              <div>
                <h2 className="text-xl font-bold text-slate-950">Select academic website features</h2>
                <p className="mt-1 text-sm text-slate-500">Select the public website areas this institution needs.</p>
              </div>
              <div className="flex flex-wrap gap-3">
                <button onClick={selectComplianceFeatures} className="rounded-full border border-blue-200 px-4 py-2 text-sm font-semibold text-blue-700 hover:bg-blue-50">Select disclosure essentials</button>
                <button onClick={() => setSelectedFeatures(new Set(allFeatures.map((feature) => feature.key)))} className="rounded-full border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50">Select all</button>
              </div>
            </div>
            <div className="space-y-5">
              {catalog.academic_feature_catalog.groups.map((group) => {
                const keys = group.features.map((feature) => feature.key);
                const groupSelected = keys.every((key) => selectedFeatures.has(key));
                return (
                  <div key={group.key} className="rounded-3xl border border-slate-200 p-5">
                    <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
                      <div>
                        <h3 className="font-bold text-slate-950">{group.title}</h3>
                        <p className="mt-1 text-sm text-slate-500">{group.description}</p>
                      </div>
                      <label className="flex items-center gap-2 text-sm font-semibold text-slate-700"><input type="checkbox" checked={groupSelected} onChange={(e) => toggleFeatureGroup(keys, e.target.checked)} /> Select group</label>
                    </div>
                    <div className="mt-4 grid gap-3 md:grid-cols-2">
                      {group.features.map((feature) => (
                        <label key={feature.key} className={`block rounded-2xl border p-4 text-sm ${featureTone(feature)}`}>
                          <div className="flex items-start gap-3">
                            <input type="checkbox" checked={selectedFeatures.has(feature.key)} onChange={() => toggleFeature(feature.key)} className="mt-1" />
                            <span><span className="font-bold text-slate-950">{feature.name}</span><span className="mt-1 block leading-6 text-slate-600">{feature.description}</span><span className="mt-2 block text-xs font-semibold text-slate-500">Owner: {feature.owner_hint} · Source: {asLabel(feature.data_source)}</span></span>
                          </div>
                        </label>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        ) : null}

        {activeStep === 3 ? (
          <div className="space-y-6">
            <div>
              <h2 className="text-xl font-bold text-slate-950">Homepage sections</h2>
              <p className="mt-1 text-sm text-slate-500">Choose public homepage blocks. The system will activate matching generated sections where possible.</p>
            </div>
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {catalog.homepage_sections.map((section) => (
                <label key={section.key} className={`rounded-3xl border p-5 text-sm ${selectedSections.has(section.key) ? "border-blue-400 bg-blue-50" : "border-slate-200 bg-white"}`}>
                  <div className="flex items-start gap-3"><input type="checkbox" checked={selectedSections.has(section.key)} onChange={() => toggleSection(section.key)} className="mt-1" /><span><span className="font-bold text-slate-950">{section.name}</span><span className="mt-1 block leading-6 text-slate-600">{section.description}</span><span className="mt-2 block text-xs font-semibold text-slate-500">{asLabel(section.source)} {section.recommended ? "· Recommended" : ""}</span></span></div>
                </label>
              ))}
            </div>
          </div>
        ) : null}

        {activeStep === 4 ? (
          <div className="space-y-6">
            <div>
              <h2 className="text-xl font-bold text-slate-950">Generation options</h2>
              <p className="mt-1 text-sm text-slate-500">Choose how the selected structure should be applied.</p>
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              {[
                { label: "Apply design preset", checked: applyDesignPreset, setter: setApplyDesignPreset, detail: "Create starter header, footer, quick links and homepage structure." },
                { label: "Create menu links", checked: createNavigation, setter: setCreateNavigation, detail: "Add navigation items for selected pages." },
                { label: "Create homepage sections", checked: createHomepageSections, setter: setCreateHomepageSections, detail: "Generate feature-related homepage blocks." },
                { label: "Force update existing records", checked: forceUpdateExisting, setter: setForceUpdateExisting, detail: "Update existing starter content where supported." },
                { label: "Deactivate unselected homepage sections", checked: deactivateUnselectedSections, setter: setDeactivateUnselectedSections, detail: "Hide homepage blocks not chosen in this wizard." },
                { label: "Publish pages immediately", checked: publishPages, setter: setPublishPages, detail: "Usually keep off. Draft pages should be reviewed first." },
              ].map((option) => (
                <label key={option.label} className="flex items-start gap-3 rounded-3xl border border-slate-200 bg-slate-50 p-5 text-sm">
                  <input type="checkbox" checked={option.checked} onChange={(e) => option.setter(e.target.checked)} className="mt-1" />
                  <span><span className="font-bold text-slate-950">{option.label}</span><span className="mt-1 block leading-6 text-slate-600">{option.detail}</span></span>
                </label>
              ))}
            </div>
          </div>
        ) : null}

        {activeStep === 5 ? (
          <div className="space-y-6">
            <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
              <div>
                <h2 className="text-xl font-bold text-slate-950">Preview</h2>
              </div>
              <button onClick={() => void runPreview()} disabled={!canPreviewOrApply} className="rounded-full bg-blue-700 px-5 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60">Refresh preview</button>
            </div>
            {plan ? (
              <div className="space-y-5">
                {plan.warnings.length ? <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">{plan.warnings.map((warning) => <p key={warning}>{warning}</p>)}</div> : null}
                <div className="rounded-3xl border border-slate-200 p-5 text-sm leading-7 text-slate-700">
                  <p><strong>Site:</strong> {plan.site_identity.site_title}</p>
                  <p><strong>Starter mode:</strong> {plan.starter.mode === "sample" ? "Edit complete sample website" : "Create my own website"}</p>
                  {plan.starter.mode === "sample" ? <p><strong>Sample blueprint:</strong> {plan.starter.demo_blueprint.label}</p> : null}
                  <p><strong>Languages:</strong> {plan.site_identity.enabled_languages.join(", ")}</p>
                  <p><strong>Features:</strong> {plan.selected.feature_count}</p>
                  <p><strong>Homepage sections:</strong> {plan.selected.homepage_section_count}</p>
                  <p><strong>Pages publish mode:</strong> {plan.actions.publish_pages ? "Publish immediately" : "Draft first"}</p>
                </div>
              </div>
            ) : (
              <div className="rounded-3xl border border-slate-200 bg-slate-50 p-8 text-center"><p className="text-sm text-slate-600">Preview the selected website setup.</p><button onClick={() => void runPreview()} disabled={!canPreviewOrApply} className="mt-4 rounded-full bg-blue-700 px-5 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60">Generate preview</button></div>
            )}
          </div>
        ) : null}

        {activeStep === 6 ? (
          <div className="space-y-6">
            <div>
              <h2 className="text-xl font-bold text-slate-950">Apply website setup</h2>
            </div>
            <div className="flex flex-wrap gap-3">
              <button onClick={() => void runPreview()} disabled={!canPreviewOrApply} className="rounded-full border border-slate-300 px-5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60">Preview again</button>
              <button onClick={() => void runApply()} disabled={!canPreviewOrApply || !plan} className="rounded-full bg-blue-700 px-6 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60">Apply website setup</button>
            </div>
            {result ? (
              <div className="space-y-5">
                <div className="rounded-3xl border border-emerald-200 bg-emerald-50 p-5 text-sm text-emerald-900">
                  <p className="font-bold">Website setup applied</p>
                  <p className="mt-1">{starterMode === "sample" ? "A complete editable sample website has been saved for this institution." : "The selected preset, identity, language options, starter pages, homepage sections and menu links have been saved for this institution."}</p>
                  <div className="mt-4 flex flex-wrap gap-3">
                    <Link href={result.public_preview_url || `/${catalog.tenant.slug}`} className="rounded-xl bg-emerald-700 px-4 py-2 font-semibold text-white hover:bg-emerald-800">Open public preview</Link>
                    <Link href="/dashboard/website/branding" className="rounded-xl border border-emerald-300 px-4 py-2 font-semibold text-emerald-900 hover:bg-emerald-100">Continue to branding</Link>
                    <Link href="/dashboard/website/pages" className="rounded-xl border border-emerald-300 px-4 py-2 font-semibold text-emerald-900 hover:bg-emerald-100">Edit generated pages</Link>
                  </div>
                </div>
              </div>
            ) : null}
          </div>
        ) : null}
      </section>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-3xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <button disabled={activeStep === 0} onClick={() => setActiveStep((step) => Math.max(0, step - 1))} className="rounded-full border border-slate-300 px-5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50">Previous</button>
        <div />
        <div className="flex gap-3">
          <button onClick={() => void runPreview()} disabled={!canPreviewOrApply} className="rounded-full border border-blue-200 px-5 py-2 text-sm font-semibold text-blue-700 hover:bg-blue-50 disabled:opacity-60">Preview</button>
          {activeStep < 6 ? <button onClick={() => setActiveStep((step) => Math.min(6, step + 1))} className="rounded-full bg-slate-950 px-5 py-2 text-sm font-semibold text-white hover:bg-slate-800">Next</button> : <button onClick={() => void runApply()} disabled={!canPreviewOrApply || !plan} className="rounded-full bg-blue-700 px-5 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:opacity-60">Apply</button>}
        </div>
      </div>
    </main>
  );
}
