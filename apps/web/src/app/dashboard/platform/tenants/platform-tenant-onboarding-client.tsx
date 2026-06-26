"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../../lib/api-client";
import {
  fetchPlatformActivationRequests,
  fetchPlatformTenantList,
  fetchPlatformTenantOnboardingOverview,
  onboardTenant,
  runTenantStarterSetup,
  updateActivationRequestAction,
  updateTenantFeatureAccess,
  updateTenantOnboardingAction,
  changePlatformTenantAdminPassword,
  type PlatformActivationRequestOverview,
  type PlatformTenantOnboardingOverview,
  type TenantOnboardingHandoff,
  type TenantOnboardingResult,
} from "../../../../lib/platform-admin";
import { downloadPlatformTenantHandoffSummary, downloadPlatformTenantStarterDataPackage } from "../../../../lib/onboarding";
import type { Tenant } from "../../../../lib/tenant";

function slugify(value: string): string {
  return value.toLowerCase().trim().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 100);
}

const ONBOARDING_FEATURE_OPTIONS = [
  { code: "ADMISSIONS", label: "Admissions information", helper: "Admission link, dates, brochure, notices and contact information only." },
  { code: "ACCREDITATION", label: "Accreditation / IQAC information", helper: "Public quality, accreditation and compliance-oriented website sections." },
  { code: "COMMUNICATION_GATEWAY", label: "Communication links", helper: "Public contact and announcement settings, not bulk messaging automation." },
];

const INSTITUTION_GROUPS = [
  {
    key: "research_institute",
    label: "Research Institute",
    subtypes: [{ value: "research_institute", label: "Research institute" }],
  },
  {
    key: "university",
    label: "University",
    subtypes: [
      { value: "central_university", label: "Central university" },
      { value: "state_university", label: "State university" },
      { value: "affiliating_university", label: "Affiliating university" },
      { value: "non_affiliating_university", label: "Non-affiliating university" },
    ],
  },
  {
    key: "college",
    label: "College",
    subtypes: [
      { value: "government_college", label: "Government college" },
      { value: "autonomous_college", label: "Autonomous college" },
      { value: "private_college", label: "Private college" },
    ],
  },
  {
    key: "deemed_university",
    label: "Deemed University",
    subtypes: [{ value: "deemed_university", label: "Deemed university" }],
  },
];

function groupForInstitutionType(institutionType: string): string {
  return INSTITUTION_GROUPS.find((group) => group.subtypes.some((subtype) => subtype.value === institutionType))?.key || "college";
}

function firstSubtypeForGroup(groupKey: string): string {
  return INSTITUTION_GROUPS.find((group) => group.key === groupKey)?.subtypes[0]?.value || "government_college";
}

const DEFAULT_FEATURES_BY_TYPE: Record<string, string[]> = {
  research_institute: ["ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"],
  central_university: ["ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"],
  state_university: ["ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"],
  affiliating_university: ["ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"],
  non_affiliating_university: ["ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"],
  deemed_university: ["ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"],
  government_college: ["ADMISSIONS", "ACCREDITATION"],
  autonomous_college: ["ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"],
  private_college: ["ADMISSIONS", "ACCREDITATION", "COMMUNICATION_GATEWAY"],
};


function fallbackHandoffForTenant(tenant: Tenant): TenantOnboardingHandoff {
  const lifecycleStatus = tenant.status === "active" ? "activated" : "needs_setup";
  return {
    tenant,
    profile: {
      id: `fallback-${tenant.id}`,
      onboarding_mode: "platform_assisted",
      lifecycle_status: lifecycleStatus,
      primary_admin_email: "",
      wizard_preset_key: "",
      design_preset_key: "",
      selected_feature_codes: [],
      login_access_code_required: false,
      notes: "",
    },
    handoff_status: lifecycleStatus,
    admin_login_url: "/auth/login",
    admin_dashboard_url: "/dashboard",
    admin_welcome_url: "/dashboard/welcome",
    public_preview_url: `/${tenant.slug}`,
    handoff_links: {},
    primary_domain: null,
    domain_summary: { total: 0, verified: 0, has_primary: false },
    onboarding: { status: lifecycleStatus, score: 0, summary: {}, next_actions: [] },
    launch: { status: "not_checked", score: 0, blockers: [], warnings: [], public_url: `/${tenant.slug}` },
    billing: { status: "not_configured", plan: null, subscription: null, warnings: [], blockers: [] },
    handoff_steps: [],
    generated_at: new Date().toISOString(),
  };
}

function fallbackOverviewFromTenants(tenants: Tenant[]): PlatformTenantOnboardingOverview {
  const rows = tenants.map(fallbackHandoffForTenant);
  return {
    summary: {
      tenant_count: rows.length,
      needs_setup: rows.filter((row) => row.handoff_status === "needs_setup").length,
      ready_for_handoff: 0,
      activated: rows.filter((row) => row.handoff_status === "activated").length,
      blocked: 0,
    },
    profile_counts: {},
    tenants: rows,
    generated_at: new Date().toISOString(),
  };
}

const DEFAULT_SETUP_BY_TYPE: Record<string, { presetKey: string; wizardPresetKey: string }> = {
  research_institute: { presetKey: "research_university", wizardPresetKey: "research_institute_complete_demo" },
  central_university: { presetKey: "university_classic", wizardPresetKey: "central_university_complete_demo" },
  state_university: { presetKey: "university_classic", wizardPresetKey: "state_university_complete_demo" },
  affiliating_university: { presetKey: "university_classic", wizardPresetKey: "affiliating_university_complete_demo" },
  non_affiliating_university: { presetKey: "university_classic", wizardPresetKey: "non_affiliating_university_complete_demo" },
  deemed_university: { presetKey: "research_university", wizardPresetKey: "deemed_university_complete_demo" },
  government_college: { presetKey: "minimal_college", wizardPresetKey: "government_college_complete_demo" },
  autonomous_college: { presetKey: "minimal_college", wizardPresetKey: "autonomous_college_complete_demo" },
  private_college: { presetKey: "minimal_college", wizardPresetKey: "private_college_complete_demo" },
};

export function PlatformTenantOnboardingClient() {
  const [name, setName] = useState("Maharaja Chhatrasal Bundelkhand University");
  const [shortName, setShortName] = useState("MCBU");
  const [slug, setSlug] = useState("mcbu");
  const [institutionGroup, setInstitutionGroup] = useState("university");
  const [institutionType, setInstitutionType] = useState("state_university");
  const [primaryEmail, setPrimaryEmail] = useState("registrar@example.edu");
  const [primaryPhone, setPrimaryPhone] = useState("");
  const [city, setCity] = useState("Chhatarpur");
  const [stateName, setStateName] = useState("Madhya Pradesh");
  const [address, setAddress] = useState("Police Line Road");
  const [adminFullName, setAdminFullName] = useState("Institution Head");
  const [adminEmail, setAdminEmail] = useState("head@example.edu");
  const [adminPhone, setAdminPhone] = useState("");
  const [adminPassword, setAdminPassword] = useState("ChangeMe12345!");
  const [presetKey, setPresetKey] = useState("university_classic");
  const [wizardPresetKey, setWizardPresetKey] = useState("state_university_complete");
  const [selectedFeatureCodes, setSelectedFeatureCodes] = useState<string[]>(DEFAULT_FEATURES_BY_TYPE.state_university);
  const [adminAccessCode, setAdminAccessCode] = useState("MCBU-2026");
  const [adminAccessCodeRequired, setAdminAccessCodeRequired] = useState(true);
  const [onboardingMode, setOnboardingMode] = useState<"platform_assisted" | "self_service" | "demo">("platform_assisted");
  const [activateNow, setActivateNow] = useState(true);
  const [runSetupWizard, setRunSetupWizard] = useState(true);
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [actionSlug, setActionSlug] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<TenantOnboardingResult | null>(null);
  const [overview, setOverview] = useState<PlatformTenantOnboardingOverview | null>(null);
  const [activationRequests, setActivationRequests] = useState<PlatformActivationRequestOverview | null>(null);

  const preview = useMemo(() => ({
    institution: name || "Institution name",
    publicUrl: `/${slug || "tenant-slug"}`,
    admin: adminEmail || "master-admin@example.edu",
    preset: presetKey,
    wizard: wizardPresetKey,
    features: selectedFeatureCodes.join(", ") || "Core website only",
    accessCode: adminAccessCodeRequired ? "Required" : "Not required",
  }), [adminAccessCodeRequired, adminEmail, name, presetKey, selectedFeatureCodes, slug, wizardPresetKey]);

  async function loadOverview() {
    setOverviewLoading(true);
    setError(null);

    let listWarning = "";

    try {
      const tenantOverview = await fetchPlatformTenantOnboardingOverview();
      setOverview(tenantOverview);
    } catch (err) {
      try {
        const tenants = await fetchPlatformTenantList();
        setOverview(fallbackOverviewFromTenants(tenants));
        listWarning = err instanceof ApiError
          ? `Institution list loaded with limited details: ${err.message}`
          : "Institution list loaded with limited details. Some onboarding details could not be read.";
      } catch (fallbackErr) {
        setOverview(null);
        setError(fallbackErr instanceof ApiError ? fallbackErr.message : "Could not load created institutions. Retry after refreshing the page.");
      }
    }

    try {
      const requestOverview = await fetchPlatformActivationRequests();
      setActivationRequests(requestOverview);
    } catch {
      setActivationRequests(null);
      listWarning = listWarning || "Created institutions loaded. Activation requests could not be loaded right now.";
    } finally {
      if (listWarning) setError(listWarning);
      setOverviewLoading(false);
    }
  }

  useEffect(() => {
    void loadOverview();
  }, []);

  useEffect(() => {
    const normalizedGroup = groupForInstitutionType(institutionType);
    if (normalizedGroup !== institutionGroup) setInstitutionGroup(normalizedGroup);
    setSelectedFeatureCodes(DEFAULT_FEATURES_BY_TYPE[institutionType] ?? DEFAULT_FEATURES_BY_TYPE.government_college);
    const setupDefaults = DEFAULT_SETUP_BY_TYPE[institutionType] ?? DEFAULT_SETUP_BY_TYPE.government_college;
    setPresetKey(setupDefaults.presetKey);
    setWizardPresetKey(setupDefaults.wizardPresetKey);
  }, [institutionType]);

  function handleInstitutionGroupChange(groupKey: string) {
    setInstitutionGroup(groupKey);
    setInstitutionType(firstSubtypeForGroup(groupKey));
  }

  function toggleFeature(code: string) {
    const allowed = DEFAULT_FEATURES_BY_TYPE[institutionType] ?? [];
    if (!allowed.includes(code)) return;
    setSelectedFeatureCodes((current) => current.includes(code) ? current.filter((item) => item !== code) : [...current, code]);
  }


  async function handleActivationRequestAction(requestId: string, action: "mark_review" | "shortlist" | "approve" | "reject" | "duplicate" | "spam") {
    setActionSlug(requestId);
    setError(null);
    try {
      await updateActivationRequestAction(requestId, action, `Activation request action from platform dashboard: ${action}`);
      await loadOverview();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update activation request.");
    } finally {
      setActionSlug(null);
    }
  }

  async function handleSubmit() {
    setSaving(true);
    setError(null);
    setResult(null);
    try {
      const created = await onboardTenant({
        name,
        short_name: shortName,
        slug,
        institution_type: institutionType,
        primary_email: primaryEmail,
        primary_phone: primaryPhone,
        address,
        city,
        state: stateName,
        country: "India",
        admin_full_name: adminFullName,
        admin_email: adminEmail,
        admin_phone: adminPhone,
        admin_password: adminPassword,
        preset_key: presetKey,
        wizard_preset_key: wizardPresetKey,
        selected_feature_codes: selectedFeatureCodes,
        admin_access_code: adminAccessCode,
        admin_access_code_required: adminAccessCodeRequired,
        onboarding_mode: onboardingMode,
        activate_now: activateNow,
        run_setup_wizard: runSetupWizard,
        onboarding_notes: notes,
      });
      setResult(created);
      await loadOverview();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create institution login.");
    } finally {
      setSaving(false);
    }
  }

  async function handleFeatureAccessUpdate(tenantSlug: string, payload: { institution_type: string; selected_feature_codes: string[]; admin_access_code?: string; admin_access_code_required?: boolean; notes?: string }) {
    setActionSlug(tenantSlug);
    setError(null);
    try {
      await updateTenantFeatureAccess(tenantSlug, payload);
      await loadOverview();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update institution feature access.");
    } finally {
      setActionSlug(null);
    }
  }

  async function handleAction(tenantSlug: string, action: "mark_ready" | "activate" | "reopen" | "block") {
    setActionSlug(tenantSlug);
    setError(null);
    try {
      await updateTenantOnboardingAction(tenantSlug, action, `Platform institution action: ${action}`);
      await loadOverview();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update institution status.");
    } finally {
      setActionSlug(null);
    }
  }

  async function handleStarterSetup(tenantSlug: string) {
    setActionSlug(tenantSlug);
    setError(null);
    try {
      await runTenantStarterSetup(tenantSlug, {
        wizard_preset_key: "state_university_complete",
        design_preset_key: "university_classic",
        publish_pages: false,
        mark_active: true,
      });
      await loadOverview();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not apply starter website setup.");
    } finally {
      setActionSlug(null);
    }
  }


  async function handleDownloadHandoff(tenantSlug: string) {
    setActionSlug(tenantSlug);
    setError(null);
    try {
      await downloadPlatformTenantHandoffSummary(tenantSlug, `${tenantSlug}_access_summary.md`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not download access summary.");
    } finally {
      setActionSlug(null);
    }
  }

  async function handleDownloadStarterPackage(tenantSlug: string) {
    setActionSlug(tenantSlug);
    setError(null);
    try {
      await downloadPlatformTenantStarterDataPackage(tenantSlug, `${tenantSlug}_starter_data_package.zip`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not download starter data package.");
    } finally {
      setActionSlug(null);
    }
  }

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="overflow-hidden rounded-[2rem] border border-indigo-100 bg-white shadow-xl shadow-indigo-100/60">
        <div className="bg-gradient-to-br from-indigo-900 via-blue-900 to-slate-950 p-7 text-white">
          <div className="flex flex-col gap-5 md:flex-row md:items-center md:justify-between">
            <div>
              <p className="text-sm font-semibold uppercase tracking-[0.25em] text-indigo-200">Super admin</p>
              <h1 className="mt-3 text-3xl font-bold tracking-tight md:text-4xl">Institution access setup</h1>
              <p className="mt-2 max-w-3xl text-sm leading-6 text-indigo-100">
                Create institutions, choose subtype, assign website features and issue master-admin access codes.
              </p>
            </div>
            <Link className="rounded-2xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard">
              Dashboard
            </Link>
          </div>
        </div>
      </header>

      {error ? <div className="mt-5 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div> : null}
      {result ? (
        <div className="mt-5 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
          <p className="font-semibold">Created {result.tenant.name} and assigned the master-admin login.</p>
          <div className="mt-3 grid gap-2 md:grid-cols-2">
            <p>Master admin: <span className="font-semibold">{result.admin_user.email}</span> {result.admin_user.was_created ? "(new user)" : "(existing user updated)"}</p>
            <p>Public preview: <Link className="font-semibold underline" href={result.handoff?.public_preview_url || result.public_site_url}>{result.handoff?.public_preview_url || result.public_site_url}</Link></p>
            <p>Login URL: <Link className="font-semibold underline" href={result.handoff?.admin_login_url || result.login_url}>{result.handoff?.admin_login_url || result.login_url}</Link></p>
            <p>Master-admin dashboard: <Link className="font-semibold underline" href={result.handoff?.admin_dashboard_url || "/dashboard"}>{result.handoff?.admin_dashboard_url || "/dashboard"}</Link></p>
          </div>
          <p className="mt-2">Selected features: <span className="font-semibold">{(result.selected_feature_codes || []).join(", ") || "Core website only"}</span></p>
          <p className="mt-1 text-xs text-emerald-950">Applied features: <span className="font-semibold">{(result.applied_feature_codes || []).join(", ") || "Core website only"}</span>.</p>
          <p className="mt-2 rounded-xl border border-emerald-200 bg-white/70 px-3 py-2 text-xs text-emerald-950">Share the initial password and institution access code securely with the institute admin.</p>
        </div>
      ) : null}

      <section className="mt-6 grid gap-6 lg:grid-cols-[0.95fr_1.05fr]">
        <div className="rounded-[2rem] border border-white/80 bg-white/90 p-6 shadow-sm backdrop-blur">
          <h2 className="text-xl font-semibold text-slate-950">Institution details</h2>
          <div className="mt-5 grid gap-4 md:grid-cols-2">
            <Field label="Institution name" value={name} onChange={(value) => { setName(value); if (!slug) setSlug(slugify(value)); }} />
            <Field label="Short name" value={shortName} onChange={setShortName} />
            <Field label="Website slug" value={slug} onChange={(value) => setSlug(slugify(value))} />
            <label className="block text-sm font-medium text-slate-700">
              Institution category
              <select className="mt-2 w-full rounded-2xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm" value={institutionGroup} onChange={(event) => handleInstitutionGroupChange(event.target.value)}>
                {INSTITUTION_GROUPS.map((group) => <option key={group.key} value={group.key}>{group.label}</option>)}
              </select>
            </label>
            <label className="block text-sm font-medium text-slate-700">
              Institution subtype
              <select className="mt-2 w-full rounded-2xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm" value={institutionType} onChange={(event) => setInstitutionType(event.target.value)}>
                {(INSTITUTION_GROUPS.find((group) => group.key === institutionGroup)?.subtypes || []).map((subtype) => (
                  <option key={subtype.value} value={subtype.value}>{subtype.label}</option>
                ))}
              </select>
            </label>
            <Field label="Primary email" value={primaryEmail} onChange={setPrimaryEmail} />
            <Field label="Primary phone" value={primaryPhone} onChange={setPrimaryPhone} />
            <Field label="City" value={city} onChange={setCity} />
            <Field label="State" value={stateName} onChange={setStateName} />
          </div>
          <label className="mt-4 block text-sm font-medium text-slate-700">
            Address
            <textarea className="mt-2 min-h-24 w-full rounded-2xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm" value={address} onChange={(event) => setAddress(event.target.value)} />
          </label>
        </div>

        <div className="rounded-[2rem] border border-white/80 bg-white/90 p-6 shadow-sm backdrop-blur">
          <h2 className="text-xl font-semibold text-slate-950">Master admin access</h2>
          <div className="mt-5 grid gap-4 md:grid-cols-2">
            <Field label="Master admin name" value={adminFullName} onChange={setAdminFullName} />
            <Field label="Master admin email" value={adminEmail} onChange={setAdminEmail} />
            <Field label="Master admin phone" value={adminPhone} onChange={setAdminPhone} />
            <Field label="Initial password" value={adminPassword} onChange={setAdminPassword} />
            <Field label="Institution access code" value={adminAccessCode} onChange={setAdminAccessCode} />
            <label className="flex items-center gap-3 pt-8 text-sm text-slate-700">
              <input type="checkbox" checked={adminAccessCodeRequired} onChange={(event) => setAdminAccessCodeRequired(event.target.checked)} />
              Require this access code at tenant admin login
            </label>
            <Field label="Design preset key" value={presetKey} onChange={setPresetKey} />
            <Field label="Sample website preset" value={wizardPresetKey} onChange={setWizardPresetKey} />
            <label className="block text-sm font-medium text-slate-700">
              Setup mode
              <select className="mt-2 w-full rounded-2xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm" value={onboardingMode} onChange={(event) => setOnboardingMode(event.target.value as "platform_assisted" | "self_service" | "demo")}>
                <option value="platform_assisted">Platform assisted</option>
                <option value="self_service">Self service</option>
                <option value="demo">Demo</option>
              </select>
            </label>
            <label className="flex items-center gap-3 pt-8 text-sm text-slate-700">
              <input type="checkbox" checked={activateNow} onChange={(event) => setActivateNow(event.target.checked)} />
              Activate institution immediately
            </label>
            <label className="flex items-center gap-3 text-sm text-slate-700 md:col-span-2">
              <input type="checkbox" checked={runSetupWizard} onChange={(event) => setRunSetupWizard(event.target.checked)} />
              Apply sample website now
            </label>
          </div>
          <div className="mt-5 rounded-2xl border border-slate-200 bg-slate-50 p-4">
            <div className="flex flex-col gap-2 md:flex-row md:items-start md:justify-between">
              <div>
                <p className="text-sm font-semibold text-slate-950">Allowed features for this institution</p>
                <p className="mt-1 text-xs leading-5 text-slate-600">Select only the website areas this institution should use. Institute admins and sub-admins will see only these allowed areas.</p>
              </div>
              <span className="rounded-full border border-blue-200 bg-white px-3 py-1 text-xs font-semibold text-blue-700">{institutionType.replaceAll("_", " ")}</span>
            </div>
            <div className="mt-4 grid gap-3">
              {ONBOARDING_FEATURE_OPTIONS.map((feature) => {
                const allowedForSubtype = (DEFAULT_FEATURES_BY_TYPE[institutionType] || []).includes(feature.code);
                return (
                <label key={feature.code} className={`flex gap-3 rounded-xl border border-slate-200 bg-white p-3 text-sm ${allowedForSubtype ? "cursor-pointer hover:border-blue-300" : "cursor-not-allowed opacity-55"}`}>
                  <input type="checkbox" disabled={!allowedForSubtype} checked={selectedFeatureCodes.includes(feature.code)} onChange={() => toggleFeature(feature.code)} />
                  <span>
                    <span className="block font-semibold text-slate-900">{feature.label}</span>
                    <span className="block text-xs leading-5 text-slate-500">{feature.helper}</span>
                    <span className="mt-1 block font-mono text-[11px] text-slate-400">{feature.code}</span>
                  </span>
                </label>
                );
              })}
            </div>

          </div>

          <label className="mt-4 block text-sm font-medium text-slate-700">
            Internal notes
            <textarea className="mt-2 min-h-20 w-full rounded-2xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm" value={notes} onChange={(event) => setNotes(event.target.value)} />
          </label>
          <div className="mt-6 rounded-2xl border border-blue-100 bg-blue-50 p-4 text-sm text-blue-950">
            <p><span className="font-semibold">Preview:</span> {preview.institution}</p>
            <p className="mt-1">Public site: {preview.publicUrl}</p>
            <p className="mt-1">Master admin: {preview.admin}</p>
            <p className="mt-1">Design preset: {preview.preset}</p>
            <p className="mt-1">Sample website preset: {preview.wizard}</p>
            <p className="mt-1">Feature access: {preview.features}</p>
            <p className="mt-1">Login access code: {preview.accessCode}</p>
          </div>
          <button disabled={saving} className="mt-5 rounded-2xl bg-blue-700 px-5 py-3 text-sm font-semibold text-white shadow-sm hover:-translate-y-0.5 hover:bg-blue-800 hover:shadow-md disabled:bg-slate-400" onClick={handleSubmit}>
            {saving ? "Creating..." : "Create institution"}
          </button>
        </div>
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-slate-500">Institution access</p>
            <h2 className="text-xl font-semibold text-slate-950">Created institutions</h2>
            <p className="mt-1 text-sm text-slate-600">Open any institution below to edit subtype, feature access, login access code, starter setup and access files.</p>
          </div>
          <button className="rounded-2xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" onClick={loadOverview}>
            Refresh
          </button>
        </div>
        {overviewLoading ? <p className="mt-4 text-sm text-slate-600">Loading institutions...</p> : null}
        {overview ? (
          <>
            <div className="mt-5 grid gap-3 md:grid-cols-5">
              {Object.entries(overview.summary).map(([key, value]) => (
                <div key={key} className="rounded-2xl border border-slate-200 bg-slate-50/90 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{labelize(key)}</p>
                  <p className="mt-1 text-2xl font-bold text-slate-950">{value}</p>
                </div>
              ))}
            </div>
            {overview.tenants.length ? (
              <div className="mt-6 grid gap-4">
                {overview.tenants.map((item) => (
                <TenantHandoffCard
                  key={item.tenant.slug}
                  item={item}
                  busy={actionSlug === item.tenant.slug}
                  onAction={handleAction}
                  onStarterSetup={handleStarterSetup}
                  onDownloadHandoff={handleDownloadHandoff}
                  onDownloadStarterPackage={handleDownloadStarterPackage}
                  onFeatureAccessUpdate={handleFeatureAccessUpdate}
                  onCredentialsUpdated={loadOverview}
                />
                ))}
              </div>
            ) : (
              <p className="mt-6 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-600">No created institutions found yet. Create an institution above, then refresh this list.</p>
            )}
          </>
        ) : !overviewLoading ? <p className="mt-4 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">Created institutions could not be loaded. Use Refresh after checking that the API container is running.</p> : null}
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-slate-500">Self-service intake</p>
            <h2 className="text-xl font-semibold text-slate-950">Activation requests</h2>
            <p className="mt-1 text-sm text-slate-600">Public requests stay in review until platform staff manually approve and onboard the institution.</p>
          </div>
          <Link className="rounded-2xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/activation-request">Open public request page</Link>
        </div>
        {activationRequests ? (
          <>
            <div className="mt-5 grid gap-3 md:grid-cols-6">
              {Object.entries(activationRequests.summary).map(([key, value]) => (
                <div key={key} className="rounded-2xl border border-slate-200 bg-slate-50/90 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{labelize(key)}</p>
                  <p className="mt-1 text-2xl font-bold text-slate-950">{value}</p>
                </div>
              ))}
            </div>
            <div className="mt-6 grid gap-4">
              {activationRequests.requests.slice(0, 12).map((request) => (
                <article key={request.id || request.public_reference} className="rounded-[1.5rem] border border-white/80 bg-white/90 p-4 shadow-sm backdrop-blur">
                  <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-lg font-semibold text-slate-950">{request.institution_name}</h3>
                        <StatusPill status={request.status} />
                      </div>
                      <p className="mt-1 text-sm text-slate-600">{request.public_reference} · {request.city || "City not set"}, {request.state || "State not set"}</p>
                      <p className="mt-1 text-sm text-slate-600">Contact: {request.contact_name || "masked"} · {request.contact_email || "masked"} · Preferred slug: /{request.preferred_slug || "not-set"}</p>
                    </div>
                    {request.id ? (
                      <div className="flex flex-wrap gap-2">
                        <button disabled={actionSlug === request.id} className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 disabled:opacity-50" onClick={() => handleActivationRequestAction(request.id!, "mark_review")}>Review</button>
                        <button disabled={actionSlug === request.id} className="rounded-xl border border-emerald-300 px-3 py-2 text-sm font-semibold text-emerald-700 disabled:opacity-50" onClick={() => handleActivationRequestAction(request.id!, "shortlist")}>Shortlist</button>
                        <button disabled={actionSlug === request.id} className="rounded-xl bg-blue-700 px-3 py-2 text-sm font-semibold text-white shadow-sm hover:bg-blue-800 disabled:bg-slate-400" onClick={() => handleActivationRequestAction(request.id!, "approve")}>Approve</button>
                        <button disabled={actionSlug === request.id} className="rounded-xl border border-red-300 px-3 py-2 text-sm font-semibold text-red-700 disabled:opacity-50" onClick={() => handleActivationRequestAction(request.id!, "reject")}>Reject</button>
                      </div>
                    ) : null}
                  </div>
                </article>
              ))}
            </div>
          </>
        ) : !overviewLoading ? <p className="mt-4 text-sm text-slate-600">No activation requests loaded.</p> : null}
      </section>

    </main>
  );
}

function TenantHandoffCard({
  item,
  busy,
  onAction,
  onStarterSetup,
  onDownloadHandoff,
  onDownloadStarterPackage,
  onFeatureAccessUpdate,
  onCredentialsUpdated,
}: {
  item: TenantOnboardingHandoff;
  busy: boolean;
  onAction: (slug: string, action: "mark_ready" | "activate" | "reopen" | "block") => void;
  onStarterSetup: (slug: string) => void;
  onDownloadHandoff: (slug: string) => void;
  onDownloadStarterPackage: (slug: string) => void;
  onFeatureAccessUpdate: (slug: string, payload: { institution_type: string; selected_feature_codes: string[]; admin_access_code?: string; admin_access_code_required?: boolean; notes?: string }) => void;
  onCredentialsUpdated: () => void;
}) {
  const [editingAccess, setEditingAccess] = useState(false);
  const [editingPassword, setEditingPassword] = useState(false);
  const [newPassword, setNewPassword] = useState("");
  const [editAdminEmail, setEditAdminEmail] = useState(item.profile.primary_admin_email || "");
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [passwordSuccess, setPasswordSuccess] = useState<string | null>(null);
  const [passwordSaving, setPasswordSaving] = useState(false);

  const [editGroup, setEditGroup] = useState(groupForInstitutionType(item.tenant.institution_type));
  const [editInstitutionType, setEditInstitutionType] = useState(item.tenant.institution_type);
  const [editFeatures, setEditFeatures] = useState<string[]>(item.profile.selected_feature_codes?.length ? item.profile.selected_feature_codes : (DEFAULT_FEATURES_BY_TYPE[item.tenant.institution_type] || []));
  const [editAccessRequired, setEditAccessRequired] = useState(Boolean(item.profile.login_access_code_required));
  const [editAccessCode, setEditAccessCode] = useState("");

  function handleEditGroupChange(groupKey: string) {
    const nextType = firstSubtypeForGroup(groupKey);
    setEditGroup(groupKey);
    setEditInstitutionType(nextType);
    setEditFeatures(DEFAULT_FEATURES_BY_TYPE[nextType] || []);
  }

  function handleEditSubtypeChange(nextType: string) {
    setEditInstitutionType(nextType);
    setEditFeatures(DEFAULT_FEATURES_BY_TYPE[nextType] || []);
  }

  function toggleEditFeature(code: string) {
    const allowed = DEFAULT_FEATURES_BY_TYPE[editInstitutionType] || [];
    if (!allowed.includes(code)) return;
    setEditFeatures((current) => current.includes(code) ? current.filter((item) => item !== code) : [...current, code]);
  }

  async function handlePasswordSave() {
    if (!editAdminEmail || !editAdminEmail.includes("@")) {
      setPasswordError("Please enter a valid administrator email.");
      return;
    }
    if (newPassword && newPassword.length < 8) {
      setPasswordError("Password must be at least 8 characters long.");
      return;
    }
    if (!newPassword && editAdminEmail === (item.profile.primary_admin_email || "")) {
      setPasswordError("Provide a new email or password to update.");
      return;
    }
    setPasswordSaving(true);
    setPasswordError(null);
    setPasswordSuccess(null);
    try {
      const res = await changePlatformTenantAdminPassword(item.tenant.slug, newPassword || undefined, editAdminEmail);
      setPasswordSuccess(res.detail || "Successfully updated admin credentials.");
      setNewPassword("");
      if (onCredentialsUpdated) {
        onCredentialsUpdated();
      }
      setTimeout(() => {
        setEditingPassword(false);
        setPasswordSuccess(null);
      }, 2500);
    } catch (err) {
      setPasswordError(err instanceof ApiError ? err.message : "Failed to change credentials.");
    } finally {
      setPasswordSaving(false);
    }
  }

  return (
    <article className="rounded-[1.5rem] border border-white/80 bg-white/90 p-4 shadow-sm backdrop-blur">
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-lg font-semibold text-slate-950">{item.tenant.name}</h3>
            <StatusPill status={item.profile.lifecycle_status} />
          </div>
          <p className="mt-1 text-sm text-slate-600">/{item.tenant.slug} · Admin: {item.profile.primary_admin_email || "not recorded"}</p>
                    <p className="mt-1 text-xs text-slate-500">Login: {item.admin_login_url} · Welcome: {item.admin_welcome_url || "/dashboard/welcome"}</p>
          <p className="mt-1 text-xs text-blue-700">Hierarchy: {groupForInstitutionType(item.tenant.institution_type).replaceAll("_", " ")} / {item.tenant.institution_type.replaceAll("_", " ")} · Features: {(item.profile.selected_feature_codes || []).join(", ") || "core only"} · Access code: {item.profile.login_access_code_required ? "required" : "not required"}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700" href={item.public_preview_url}>Preview</Link>
          <Link className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700" href={item.admin_login_url}>Login</Link>
          <button disabled={busy} className="rounded-xl border border-blue-300 bg-blue-50 px-3 py-2 text-sm font-semibold text-blue-800 disabled:opacity-50" onClick={() => { setEditingAccess((value) => !value); setEditingPassword(false); }}>Edit type / key</button>
          <button disabled={busy} className="rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-sm font-semibold text-amber-800 disabled:opacity-50" onClick={() => { setEditingPassword((value) => !value); setEditingAccess(false); setEditAdminEmail(item.profile.primary_admin_email || ""); }}>Edit Credentials</button>
          <button disabled={busy} className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 disabled:opacity-50" onClick={() => onStarterSetup(item.tenant.slug)}>Apply sample</button>
          <button disabled={busy} className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 disabled:opacity-50" onClick={() => onDownloadHandoff(item.tenant.slug)}>Access sheet</button>
          <button disabled={busy} className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 disabled:opacity-50" onClick={() => onDownloadStarterPackage(item.tenant.slug)}>Starter files</button>
          <button disabled={busy} className="rounded-xl border border-emerald-300 px-3 py-2 text-sm font-semibold text-emerald-700 disabled:opacity-50" onClick={() => onAction(item.tenant.slug, "mark_ready")}>Mark ready</button>
          <button disabled={busy} className="rounded-xl bg-blue-700 px-3 py-2 text-sm font-semibold text-white shadow-sm hover:bg-blue-800 disabled:bg-slate-400" onClick={() => onAction(item.tenant.slug, "activate")}>Activate</button>
          <button disabled={busy} className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 disabled:opacity-50" onClick={() => onAction(item.tenant.slug, "reopen")}>Reopen</button>
        </div>
      </div>
      {editingAccess ? (
        <div className="mt-4 rounded-2xl border border-blue-200 bg-blue-50 p-4">
          <p className="text-sm font-semibold text-blue-950">Edit institution type and feature access</p>
          <p className="mt-1 text-xs text-blue-800">Only the platform superuser can change these values.</p>
          <div className="mt-3 grid gap-3 md:grid-cols-2">
            <label className="text-sm font-medium text-blue-950">
              Institution category
              <select className="mt-1 w-full rounded-xl border border-blue-200 bg-white px-3 py-2 text-sm" value={editGroup} onChange={(event) => handleEditGroupChange(event.target.value)}>
                {INSTITUTION_GROUPS.map((group) => <option key={group.key} value={group.key}>{group.label}</option>)}
              </select>
            </label>
            <label className="text-sm font-medium text-blue-950">
              Institution subtype
              <select className="mt-1 w-full rounded-xl border border-blue-200 bg-white px-3 py-2 text-sm" value={editInstitutionType} onChange={(event) => handleEditSubtypeChange(event.target.value)}>
                {(INSTITUTION_GROUPS.find((group) => group.key === editGroup)?.subtypes || []).map((subtype) => <option key={subtype.value} value={subtype.value}>{subtype.label}</option>)}
              </select>
            </label>
          </div>
          <div className="mt-3 grid gap-2 md:grid-cols-3">
            {ONBOARDING_FEATURE_OPTIONS.map((feature) => {
              const allowed = (DEFAULT_FEATURES_BY_TYPE[editInstitutionType] || []).includes(feature.code);
              return (
                <label key={feature.code} className={`rounded-xl border bg-white p-3 text-xs ${allowed ? "border-blue-200" : "border-slate-200 opacity-50"}`}>
                  <input className="mr-2" type="checkbox" disabled={!allowed} checked={editFeatures.includes(feature.code)} onChange={() => toggleEditFeature(feature.code)} />
                  <span className="font-semibold">{feature.label}</span>
                </label>
              );
            })}
          </div>
          <div className="mt-3 grid gap-3 md:grid-cols-2">
            <label className="flex items-center gap-2 text-sm text-blue-950">
              <input type="checkbox" checked={editAccessRequired} onChange={(event) => setEditAccessRequired(event.target.checked)} />
              Require institution access code at login
            </label>
            <label className="text-sm font-medium text-blue-950">
              New access code, leave blank to keep current
              <input className="mt-1 w-full rounded-xl border border-blue-200 bg-white px-3 py-2 text-sm" value={editAccessCode} onChange={(event) => setEditAccessCode(event.target.value)} />
            </label>
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            <button disabled={busy} className="rounded-xl bg-blue-700 px-3 py-2 text-sm font-semibold text-white shadow-sm hover:bg-blue-800 disabled:bg-slate-400" onClick={() => onFeatureAccessUpdate(item.tenant.slug, { institution_type: editInstitutionType, selected_feature_codes: editFeatures, admin_access_code: editAccessCode, admin_access_code_required: editAccessRequired, notes: "Platform hierarchy and feature access updated." })}>Save access</button>
            <button className="rounded-xl border border-blue-300 px-3 py-2 text-sm font-semibold text-blue-800" onClick={() => setEditingAccess(false)}>Cancel</button>
          </div>
        </div>
      ) : null}
      {editingPassword ? (
        <div className="mt-4 rounded-2xl border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-semibold text-amber-950">Edit Administrator Credentials</p>
          <p className="mt-1 text-xs text-amber-800">Change login email and/or reset password for the primary admin user.</p>
          <div className="mt-3 flex max-w-md flex-col gap-3">
            <label className="block text-xs font-semibold uppercase tracking-wide text-amber-900">
              Admin Login Email
              <input
                className="mt-1 w-full rounded-xl border border-amber-200 bg-white px-3 py-2 text-sm text-slate-900"
                type="email"
                placeholder="Enter administrator email"
                value={editAdminEmail}
                onChange={(e) => setEditAdminEmail(e.target.value)}
              />
            </label>
            <label className="block text-xs font-semibold uppercase tracking-wide text-amber-900">
              New Password (leave blank to keep current)
              <input
                className="mt-1 w-full rounded-xl border border-amber-200 bg-white px-3 py-2 text-sm text-slate-900"
                type="password"
                placeholder="Enter new admin password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
              />
            </label>
            {passwordError ? <p className="text-xs text-red-600 font-semibold">{passwordError}</p> : null}
            {passwordSuccess ? <p className="text-xs text-emerald-700 font-semibold">{passwordSuccess}</p> : null}
            <div className="flex gap-2 mt-2">
              <button
                disabled={passwordSaving}
                className="rounded-xl bg-amber-700 px-3 py-2 text-sm font-semibold text-white hover:bg-amber-800 disabled:bg-slate-400"
                onClick={handlePasswordSave}
              >
                {passwordSaving ? "Saving..." : "Save Credentials"}
              </button>
              <button
                className="rounded-xl border border-amber-300 px-3 py-2 text-sm font-semibold text-amber-800"
                onClick={() => { setEditingPassword(false); setPasswordError(null); setPasswordSuccess(null); }}
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </article>
  );
}

function Field({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return (
    <label className="block text-sm font-medium text-slate-700">
      {label}
      <input className="mt-2 w-full rounded-2xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm" value={value} onChange={(event) => onChange(event.target.value)} />
    </label>
  );
}

function StatusPill({ status, compact = false }: { status: string; compact?: boolean }) {
  const tone = status.includes("block") || status === "needs_setup" ? "border-red-200 bg-red-50 text-red-700" : status.includes("ready") || status === "done" || status === "activated" ? "border-emerald-200 bg-emerald-50 text-emerald-700" : "border-amber-200 bg-amber-50 text-amber-700";
  return <span className={`rounded-full border px-2 py-0.5 font-semibold ${compact ? "text-[10px]" : "text-xs"} ${tone}`}>{labelize(status)}</span>;
}

function labelize(value: string): string {
  return value.replace(/_/g, " ").replace(/\b\w/g, (char) => char.toUpperCase());
}
