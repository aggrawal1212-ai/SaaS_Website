"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { ApiError } from "../../lib/api-client";
import {
  fetchActivationRequestConfig,
  fetchActivationRequestStatus,
  submitActivationRequest,
  type ActivationRequestConfig,
} from "../../lib/activation-request";
import type { TenantActivationRequestCreateResult, TenantActivationRequestRecord } from "../../lib/platform-admin";

function slugify(value: string): string {
  return value.toLowerCase().trim().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 100);
}

export function ActivationRequestClient() {
  const [config, setConfig] = useState<ActivationRequestConfig | null>(null);
  const [institutionName, setInstitutionName] = useState("");
  const [institutionType, setInstitutionType] = useState("government_college");
  const [preferredSlug, setPreferredSlug] = useState("");
  const [city, setCity] = useState("");
  const [stateName, setStateName] = useState("");
  const [websiteUrl, setWebsiteUrl] = useState("");
  const [contactName, setContactName] = useState("");
  const [designation, setDesignation] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [contactPhone, setContactPhone] = useState("");
  const [message, setMessage] = useState("");
  const [consentContact, setConsentContact] = useState(false);
  const [consentTerms, setConsentTerms] = useState(false);
  const [honeypot, setHoneypot] = useState("");
  const [result, setResult] = useState<TenantActivationRequestCreateResult | null>(null);
  const [statusReference, setStatusReference] = useState("");
  const [statusToken, setStatusToken] = useState("");
  const [statusResult, setStatusResult] = useState<TenantActivationRequestRecord | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const previewSlug = useMemo(() => preferredSlug || slugify(institutionName), [institutionName, preferredSlug]);

  useEffect(() => {
    fetchActivationRequestConfig().then(setConfig).catch(() => setConfig(null));
  }, []);

  async function handleSubmit() {
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const response = await submitActivationRequest({
        institution_name: institutionName,
        institution_type: institutionType,
        preferred_slug: previewSlug,
        website_url: websiteUrl,
        city,
        state: stateName,
        country: "India",
        contact_name: contactName,
        contact_designation: designation,
        contact_email: contactEmail,
        contact_phone: contactPhone,
        message,
        consent_contact: consentContact,
        consent_terms: consentTerms,
        honeypot,
      });
      setResult(response);
      if (response.public_reference && response.public_reference !== "received") setStatusReference(response.public_reference);
      if (response.status_lookup_token) setStatusToken(response.status_lookup_token);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit activation request.");
    } finally {
      setBusy(false);
    }
  }

  async function handleLookup() {
    setBusy(true);
    setError(null);
    setStatusResult(null);
    try {
      setStatusResult(await fetchActivationRequestStatus(statusReference, statusToken));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not find activation request status.");
    } finally {
      setBusy(false);
    }
  }

  const disabled = !config?.enabled;

  return (
    <main className="mx-auto max-w-6xl px-6 py-10">
      <header className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Institution onboarding</p>
        <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Request institution activation</h1>
        <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
          Submit your institution details for platform review. This request does not create login access automatically; the platform team reviews it first and then completes onboarding.
        </p>
        <div className="mt-4 flex flex-wrap gap-3">
          <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" href="/">
            Back to home
          </Link>
          <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50" href="/auth/login">
            Admin login
          </Link>
        </div>
      </header>

      {disabled ? (
        <div className="mt-6 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          Self-service activation requests are currently disabled for this deployment. Platform staff can still create institutions manually.
        </div>
      ) : null}
      {error ? <div className="mt-6 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div> : null}
      {result ? (
        <div className="mt-6 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
          <p className="font-semibold">Request received.</p>
          <p className="mt-1">Reference: <span className="font-mono">{result.public_reference}</span></p>
          {result.status_lookup_token ? <p className="mt-1">Lookup token: <span className="font-mono">{result.status_lookup_token}</span></p> : null}
          <p className="mt-1">Keep this reference and token. The token is shown only once.</p>
        </div>
      ) : null}

      <section className="mt-6 grid gap-6 lg:grid-cols-[1fr_0.8fr]">
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-xl font-semibold text-slate-950">Institution details</h2>
          <div className="mt-5 grid gap-4 md:grid-cols-2">
            <Field label="Institution name" value={institutionName} onChange={(value) => { setInstitutionName(value); if (!preferredSlug) setPreferredSlug(slugify(value)); }} />
            <label className="block text-sm font-medium text-slate-700">
              Institution type
              <select className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" value={institutionType} onChange={(event) => setInstitutionType(event.target.value)}>
                <option value="research_institute">Research institute</option>
                <option value="central_university">Central university</option>
                <option value="state_university">State university</option>
                <option value="affiliating_university">Affiliating university</option>
                <option value="non_affiliating_university">Non-affiliating university</option>
                <option value="deemed_university">Deemed university</option>
                <option value="government_college">Government college</option>
                <option value="autonomous_college">Autonomous college</option>
                <option value="private_college">Private college</option>
              </select>
            </label>
            <Field label="Preferred public slug" value={preferredSlug} onChange={(value) => setPreferredSlug(slugify(value))} />
            <Field label="Existing website URL" value={websiteUrl} onChange={setWebsiteUrl} />
            <Field label="City" value={city} onChange={setCity} />
            <Field label="State" value={stateName} onChange={setStateName} />
          </div>
          <div className="mt-4 rounded-2xl border border-blue-100 bg-blue-50 p-4 text-sm text-blue-950">
            Preferred preview path: /{previewSlug || "institution-slug"}
          </div>
        </div>

        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-xl font-semibold text-slate-950">Contact person</h2>
          <div className="mt-5 grid gap-4">
            <Field label="Contact name" value={contactName} onChange={setContactName} />
            <Field label="Designation" value={designation} onChange={setDesignation} />
            <Field label="Official email" value={contactEmail} onChange={setContactEmail} />
            <Field label="Phone" value={contactPhone} onChange={setContactPhone} />
            <label className="block text-sm font-medium text-slate-700">
              Message
              <textarea className="mt-2 min-h-24 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" value={message} onChange={(event) => setMessage(event.target.value)} />
            </label>
            <label className="hidden">
              Leave this field empty
              <input value={honeypot} onChange={(event) => setHoneypot(event.target.value)} />
            </label>
            <label className="flex gap-3 text-sm text-slate-700">
              <input type="checkbox" checked={consentContact} onChange={(event) => setConsentContact(event.target.checked)} />
              I agree to be contacted about this activation request.
            </label>
            <label className="flex gap-3 text-sm text-slate-700">
              <input type="checkbox" checked={consentTerms} onChange={(event) => setConsentTerms(event.target.checked)} />
              I confirm this request is submitted by or for the named institution.
            </label>
            <button disabled={busy || disabled} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:bg-slate-400" onClick={handleSubmit}>
              {busy ? "Submitting..." : "Submit activation request"}
            </button>
          </div>
        </div>
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-xl font-semibold text-slate-950">Check request status</h2>
        <div className="mt-5 grid gap-4 md:grid-cols-[1fr_1fr_auto]">
          <Field label="Reference" value={statusReference} onChange={setStatusReference} />
          <Field label="Lookup token" value={statusToken} onChange={setStatusToken} />
          <button disabled={busy} className="self-end rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50" onClick={handleLookup}>Check</button>
        </div>
        {statusResult ? (
          <div className="mt-5 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700">
            <p><span className="font-semibold">Status:</span> {statusResult.status}</p>
            <p className="mt-1"><span className="font-semibold">Institution:</span> {statusResult.institution_name}</p>
            <p className="mt-1"><span className="font-semibold">Review note:</span> {statusResult.review_notes || "Request received."}</p>
          </div>
        ) : null}
      </section>
    </main>
  );
}

function Field({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return (
    <label className="block text-sm font-medium text-slate-700">
      {label}
      <input className="mt-2 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900" value={value} onChange={(event) => onChange(event.target.value)} />
    </label>
  );
}
