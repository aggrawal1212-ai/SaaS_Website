"use client";

import Link from "next/link";
import { type FormEvent, type ReactNode, useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../../lib/api-client";
import { fetchCurrentUser, type CurrentUser } from "../../../../lib/auth";
import { hasPermission } from "../../../../lib/permissions";
import {
  createSubAdminAccess,
  fetchDepartmentOptions,
  fetchSubAdminAccessCatalog,
  fetchSubAdminAccessProfiles,
  fetchWebsitePageOptions,
  removeSubAdminAccess,
  updateSubAdminAccess,
  type DepartmentOption,
  type SubAdminAccessArea,
  type SubAdminAccessCatalog,
  type SubAdminAccessPayload,
  type SubAdminAccessProfile,
  type SubAdminAccessTemplate,
  type WebsitePageOption,
} from "../../../../lib/user-role-admin";

const INPUT_CLASS = "w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 outline-none focus:border-blue-500 disabled:cursor-not-allowed disabled:bg-slate-100";

type Message = { type: "success" | "error"; text: string } | null;

type FormState = Required<Pick<SubAdminAccessPayload, "email" | "full_name" | "phone" | "password" | "designation" | "access_template_key" | "page_scope" | "notes">> & {
  area_keys: string[];
  page_ids: string[];
  department_ids: string[];
  can_review: boolean;
  can_publish: boolean;
};

const EMPTY_FORM: FormState = {
  email: "",
  full_name: "",
  phone: "",
  password: "",
  designation: "",
  access_template_key: "page_editor",
  area_keys: [],
  page_scope: "selected_pages",
  page_ids: [],
  department_ids: [],
  can_review: false,
  can_publish: false,
  notes: "",
};

export function SubAdminAccessClient() {
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null);
  const [catalog, setCatalog] = useState<SubAdminAccessCatalog | null>(null);
  const [profiles, setProfiles] = useState<SubAdminAccessProfile[]>([]);
  const [pages, setPages] = useState<WebsitePageOption[]>([]);
  const [departments, setDepartments] = useState<DepartmentOption[]>([]);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [message, setMessage] = useState<Message>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [search, setSearch] = useState("");

  const canViewUsers = hasPermission(currentUser, "users.view");
  const canInviteUsers = hasPermission(currentUser, "users.invite");
  const canUpdateUsers = hasPermission(currentUser, "users.update");
  const canRemoveUsers = hasPermission(currentUser, "users.suspend");
  const canSave = editingId ? canUpdateUsers : canInviteUsers;

  useEffect(() => {
    let mounted = true;
    async function load() {
      setLoading(true);
      setMessage(null);
      try {
        const user = await fetchCurrentUser();
        if (!mounted) return;
        setCurrentUser(user);
        const [catalogPayload, profileRows, pageRows, departmentRows] = await Promise.all([
          user.permissions.includes("users.view") ? fetchSubAdminAccessCatalog() : Promise.resolve(null),
          user.permissions.includes("users.view") ? fetchSubAdminAccessProfiles() : Promise.resolve([]),
          user.permissions.includes("website.view") ? fetchWebsitePageOptions() : Promise.resolve([]),
          user.permissions.includes("academics.manage_departments") ? fetchDepartmentOptions() : Promise.resolve([]),
        ]);
        if (!mounted) return;
        setCatalog(catalogPayload);
        setProfiles(profileRows);
        setPages(pageRows);
        setDepartments(departmentRows);
        if (catalogPayload) applyTemplate(catalogPayload.templates.find((item) => item.key === catalogPayload.default_template_key) ?? catalogPayload.templates[0], catalogPayload, false);
      } catch (error) {
        if (!mounted) return;
        if (error instanceof ApiError && error.status === 401) {
          window.location.href = "/auth/login";
          return;
        }
        setMessage({ type: "error", text: errorMessage(error) });
      } finally {
        if (mounted) setLoading(false);
      }
    }
    load();
    return () => { mounted = false; };
  }, []);

  const tenant = currentUser?.current_tenant ?? currentUser?.memberships[0]?.tenant ?? null;
  const selectedTemplate = catalog?.templates.find((item) => item.key === form.access_template_key) ?? null;
  const selectedAreas = useMemo(() => catalog?.areas.filter((area) => form.area_keys.includes(area.key)) ?? [], [catalog, form.area_keys]);
  const selectedFeatureCodes = catalog?.selected_feature_codes ?? [];
  const assignablePages = useMemo(() => pages.filter((page) => pageIsAssignableForSelectedFeatures(page, selectedFeatureCodes)), [pages, selectedFeatureCodes]);
  const permissionEstimate = useMemo(() => estimatePermissionCodes(selectedAreas, form.can_review, form.can_publish, form.page_scope, selectedFeatureCodes), [selectedAreas, form.can_review, form.can_publish, form.page_scope, selectedFeatureCodes]);
  const filteredProfiles = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return profiles;
    return profiles.filter((profile) => [
      profile.membership.user.full_name,
      profile.membership.user.email,
      profile.membership.designation,
      profile.access_template_key,
      profile.area_keys.join(" "),
      profile.assigned_pages.map((page) => page.title).join(" "),
    ].some((value) => value.toLowerCase().includes(query)));
  }, [profiles, search]);

  function resetForm() {
    setEditingId(null);
    if (catalog) {
      const template = catalog.templates.find((item) => item.key === catalog.default_template_key) ?? catalog.templates[0];
      applyTemplate(template, catalog, true);
    } else {
      setForm(EMPTY_FORM);
    }
  }

  function applyTemplate(template: SubAdminAccessTemplate | undefined, sourceCatalog: SubAdminAccessCatalog | null = catalog, preserveUserFields = true) {
    if (!template || !sourceCatalog) return;
    setForm((current) => ({
      ...current,
      ...(preserveUserFields ? {} : { email: "", full_name: "", phone: "", password: "", designation: "", notes: "" }),
      access_template_key: template.key,
      area_keys: template.area_keys,
      page_scope: template.page_scope,
      can_review: template.can_review,
      can_publish: template.can_publish,
      page_ids: template.page_scope === "selected_pages" ? current.page_ids : [],
    }));
  }

  function editProfile(profile: SubAdminAccessProfile) {
    setEditingId(profile.id);
    setForm({
      email: profile.membership.user.email,
      full_name: profile.membership.user.full_name,
      phone: profile.membership.user.phone ?? "",
      password: "",
      designation: profile.membership.designation,
      access_template_key: profile.access_template_key,
      area_keys: profile.area_keys,
      page_scope: profile.page_scope,
      page_ids: profile.assigned_pages.map((page) => page.id),
      department_ids: profile.assigned_departments.map((department) => department.id),
      can_review: profile.can_review,
      can_publish: profile.can_publish,
      notes: profile.notes,
    });
    setMessage(null);
  }

  function toggleArea(key: string) {
    setForm((current) => ({
      ...current,
      access_template_key: "custom",
      area_keys: current.area_keys.includes(key)
        ? current.area_keys.filter((item) => item !== key)
        : [...current.area_keys, key],
    }));
  }

  function togglePage(id: string) {
    setForm((current) => ({
      ...current,
      page_ids: current.page_ids.includes(id) ? current.page_ids.filter((item) => item !== id) : [...current.page_ids, id],
    }));
  }

  function toggleDepartment(id: string) {
    setForm((current) => ({
      ...current,
      department_ids: current.department_ids.includes(id) ? current.department_ids.filter((item) => item !== id) : [...current.department_ids, id],
    }));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canSave) {
      setMessage({ type: "error", text: "Your current role cannot save sub-admin access." });
      return;
    }
    setSaving(true);
    setMessage(null);
    try {
      const payload = buildPayload(form, Boolean(editingId));
      const saved = editingId ? await updateSubAdminAccess(editingId, payload) : await createSubAdminAccess(payload);
      setProfiles((current) => upsertById(current, saved));
      resetForm();
      setMessage({ type: "success", text: `Sub-admin access ${editingId ? "updated" : "created"}.` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function handleRemove(profile: SubAdminAccessProfile) {
    if (!canRemoveUsers) {
      setMessage({ type: "error", text: "Your current role cannot remove users." });
      return;
    }
    if (!window.confirm(`Remove website access for ${profile.membership.user.email}?`)) return;
    setSaving(true);
    setMessage(null);
    try {
      await removeSubAdminAccess(profile.id);
      setProfiles((current) => current.map((item) => item.id === profile.id ? { ...item, membership: { ...item.membership, status: "removed" } } : item));
      setMessage({ type: "success", text: "Sub-admin membership marked as removed." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return <main className="mx-auto max-w-6xl px-6 py-10"><Panel><p className="text-sm font-medium text-slate-600">Loading sub-admin access...</p></Panel></main>;
  }

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Sub-admin access</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">{tenant?.name ?? "Institution"}</h1>
            <p className="mt-2 max-w-3xl text-sm text-slate-600">
              Create focused website users only for the website areas enabled by the platform superuser. Hidden features cannot be assigned here.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard/users">Advanced users & roles</Link>
            <Link className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800" href="/dashboard/website/pages">Pages</Link>
          </div>
        </div>
        {message ? <MessageBox message={message} /> : null}
      </header>

      {catalog ? (
        <section className="mt-6 rounded-3xl border border-blue-100 bg-blue-50 p-5">
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Platform-enabled feature surface</p>
          <h2 className="mt-1 text-lg font-semibold text-slate-950">{catalog.institution_profile?.category_label ?? "Institution"} · {catalog.institution_profile?.subtype_label ?? catalog.tenant.institution_type ?? "Subtype"}</h2>
          <p className="mt-2 text-sm text-slate-700">{catalog.scope_note ?? "Sub-admin access is filtered by platform feature selection."}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            {(catalog.selected_feature_codes.length ? catalog.selected_feature_codes : ["CORE_WEBSITE"]).map((code) => <span key={code} className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-blue-700 ring-1 ring-blue-200">{code.replaceAll("_", " ")}</span>)}
          </div>
          {catalog.disabled_areas.length ? (
            <p className="mt-3 text-xs text-slate-600">Locked areas: {catalog.disabled_areas.map((area) => `${area.label} (${area.reason})`).join("; ")}</p>
          ) : null}
        </section>
      ) : null}

      <section className="mt-6 grid gap-4 md:grid-cols-4">
        <MetricCard label="Sub-admins" value={String(profiles.length)} helper={`${profiles.filter((item) => item.membership.status === "active").length} active`} />
        <MetricCard label="Templates" value={String(catalog?.templates.length ?? 0)} helper="Plain-language presets" />
        <MetricCard label="Pages assignable" value={String(assignablePages.length)} helper="Feature-filtered pages" />
        <MetricCard label="Save access" value={canSave ? "Allowed" : "Read-only"} helper="Based on your role" />
      </section>

      {!canViewUsers ? (
        <section className="mt-6"><Panel><p className="text-sm text-amber-700">You do not have permission to view users.</p></Panel></section>
      ) : (
        <section className="mt-6 grid gap-6 xl:grid-cols-[0.95fr_1.05fr]">
          <form className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm" onSubmit={handleSubmit}>
            <h2 className="text-xl font-semibold text-slate-950">{editingId ? "Edit sub-admin access" : "Create sub-admin"}</h2>
            <p className="mt-1 text-sm text-slate-600">Select a simple access template first. Adjust areas only when needed.</p>

            <div className="mt-5 grid gap-4 md:grid-cols-2">
              <Field label="Full name"><input className={INPUT_CLASS} required value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })} /></Field>
              <Field label="Email"><input className={INPUT_CLASS} required type="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></Field>
              <Field label="Phone"><input className={INPUT_CLASS} value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} /></Field>
              <Field label="Designation"><input className={INPUT_CLASS} value={form.designation} onChange={(event) => setForm({ ...form, designation: event.target.value })} /></Field>
              <Field label={editingId ? "New password (optional)" : "Temporary password"}><input className={INPUT_CLASS} required={!editingId} type="password" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} /></Field>
              <Field label="Page scope">
                <select className={INPUT_CLASS} value={form.page_scope} onChange={(event) => setForm({ ...form, page_scope: event.target.value })}>
                  {(catalog?.page_scopes ?? []).map((scope) => <option key={scope.value} value={scope.value}>{scope.label}</option>)}
                </select>
              </Field>
            </div>

            <div className="mt-5">
              <p className="text-sm font-semibold text-slate-800">Access template</p>
              <div className="mt-3 grid gap-3 md:grid-cols-2">
                {(catalog?.templates ?? []).map((template) => (
                  <button key={template.key} type="button" className={`rounded-2xl border p-4 text-left text-sm transition ${form.access_template_key === template.key ? "border-blue-500 bg-blue-50" : "border-slate-200 hover:border-blue-300"}`} onClick={() => applyTemplate(template)}>
                    <span className="font-semibold text-slate-950">{template.label}</span>
                    <span className="mt-1 block text-xs text-slate-600">{template.description}</span>
                  </button>
                ))}
              </div>
              {selectedTemplate ? <p className="mt-2 text-xs text-blue-700">Selected: {selectedTemplate.label}</p> : null}
            </div>

            <div className="mt-5">
              <p className="text-sm font-semibold text-slate-800">Allowed website areas</p>
              <div className="mt-3 grid gap-2 md:grid-cols-2">
                {(catalog?.areas ?? []).map((area) => (
                  <label key={area.key} className="flex cursor-pointer items-start gap-3 rounded-2xl border border-slate-200 p-3 text-sm hover:border-blue-300">
                    <input className="mt-1" type="checkbox" checked={form.area_keys.includes(area.key)} onChange={() => toggleArea(area.key)} />
                    <span><span className="font-semibold text-slate-900">{area.label}</span><span className="mt-1 block text-xs text-slate-500">{area.description}</span>{area.required_feature_code ? <span className="mt-1 block text-xs font-medium text-blue-700">Requires {area.required_feature_code.replaceAll("_", " ")}</span> : null}</span>
                  </label>
                ))}
              </div>
            </div>

            {form.page_scope === "selected_pages" ? (
              <AssignmentPicker title="Assigned pages" emptyText="No pages are available yet. Create draft pages first." items={assignablePages.map((page) => ({ id: page.id, label: page.title, helper: `${page.slug} · ${page.status}` }))} selectedIds={form.page_ids} onToggle={togglePage} />
            ) : null}

            {departments.length ? (
              <AssignmentPicker title="Assigned departments" emptyText="No departments are available." items={departments.map((department) => ({ id: department.id, label: department.name, helper: [department.code, department.status].filter(Boolean).join(" · ") }))} selectedIds={form.department_ids} onToggle={toggleDepartment} />
            ) : null}

            <div className="mt-5 grid gap-3 md:grid-cols-2">
              <label className="flex items-start gap-3 rounded-2xl border border-slate-200 p-3 text-sm"><input className="mt-1" type="checkbox" checked={form.can_review} onChange={(event) => setForm({ ...form, can_review: event.target.checked })} /><span><span className="font-semibold text-slate-900">Allow review</span><span className="block text-xs text-slate-500">Can review submitted website content.</span></span></label>
              <label className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-3 text-sm"><input className="mt-1" type="checkbox" checked={form.can_publish} onChange={(event) => setForm({ ...form, can_publish: event.target.checked })} /><span><span className="font-semibold text-slate-900">Allow publishing</span><span className="block text-xs text-slate-600">Use only for trusted final publishers.</span></span></label>
            </div>

            <Field label="Notes for Master Admin"><textarea className={`${INPUT_CLASS} min-h-20`} value={form.notes} onChange={(event) => setForm({ ...form, notes: event.target.value })} /></Field>

            <div className="mt-5 rounded-2xl border border-slate-200 bg-slate-50 p-4">
              <p className="text-sm font-semibold text-slate-900">Permission preview</p>
              <p className="mt-1 text-xs text-slate-600">The backend will create/update a managed role with approximately these permissions. User and role management are never granted by this no-code builder.</p>
              <div className="mt-3 flex flex-wrap gap-2">
                {permissionEstimate.map((code) => <span key={code} className="rounded-full bg-white px-2.5 py-1 text-xs font-medium text-slate-700 ring-1 ring-slate-200">{code}</span>)}
              </div>
            </div>

            <div className="mt-6 flex flex-wrap gap-3">
              <button disabled={!canSave || saving} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:bg-slate-300" type="submit">{saving ? "Saving..." : editingId ? "Update access" : "Create sub-admin"}</button>
              {editingId ? <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700" type="button" onClick={resetForm}>Cancel edit</button> : null}
            </div>
          </form>

          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
              <div><h2 className="text-xl font-semibold text-slate-950">Existing sub-admins</h2><p className="mt-1 text-sm text-slate-600">Focused website access assignments for this institution.</p></div>
              <input className="rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500" placeholder="Search..." value={search} onChange={(event) => setSearch(event.target.value)} />
            </div>
            <div className="mt-5 space-y-3">
              {filteredProfiles.length ? filteredProfiles.map((profile) => <SubAdminCard key={profile.id} profile={profile} onEdit={editProfile} onRemove={handleRemove} canEdit={canUpdateUsers} canRemove={canRemoveUsers} />) : <EmptyState text="No sub-admin access records found." />}
            </div>
          </div>
        </section>
      )}
    </main>
  );
}

function buildPayload(form: FormState, editing: boolean): SubAdminAccessPayload {
  const payload: SubAdminAccessPayload = {
    email: form.email.trim(),
    full_name: form.full_name.trim(),
    phone: form.phone.trim(),
    designation: form.designation.trim(),
    access_template_key: form.access_template_key,
    area_keys: form.area_keys,
    page_scope: form.page_scope,
    page_ids: form.page_ids,
    department_ids: form.department_ids,
    can_review: form.can_review,
    can_publish: form.can_publish,
    notes: form.notes.trim(),
    status: "active",
    membership_type: "staff",
  };
  if (form.password || !editing) payload.password = form.password;
  return payload;
}

function estimatePermissionCodes(areas: SubAdminAccessArea[], canReview: boolean, canPublish: boolean, pageScope: string, selectedFeatureCodes: string[]): string[] {
  const blocked = ["users.", "roles.", "platform.", "admissions.manage_", "payments.", "exams."];
  const selected = new Set(selectedFeatureCodes);
  const codes = ["website.view", "website.preview", ...areas.flatMap((area) => area.permission_codes)];
  if (canReview) codes.push("website.pages.review", "website.compliance.view");
  if (canPublish) {
    codes.push("website.pages.publish", "documents.publish", "notices.publish", "website.health.view");
    if (selected.has("ACCREDITATION")) codes.push("website.compliance.publish");
  }
  const unique = Array.from(new Set(codes)).filter((code) => !blocked.some((prefix) => code.startsWith(prefix)));
  if (pageScope === "selected_pages" && !areas.some((area) => area.key === "all_pages")) return unique.filter((code) => code !== "website.pages.create");
  return unique;
}

function pageIsAssignableForSelectedFeatures(page: WebsitePageOption, selectedFeatureCodes: string[]): boolean {
  const selected = new Set(selectedFeatureCodes);
  const slug = page.slug.toLowerCase();
  const pageType = page.page_type_key.toLowerCase();
  if ((pageType === "admission_page" || slug.includes("admission") || slug.includes("prospectus")) && !selected.has("ADMISSIONS")) return false;
  if ((["iqac_page", "naac_page", "nirf_page"].includes(pageType) || ["iqac", "naac", "nirf", "aqar", "accreditation"].some((token) => slug.includes(token))) && !selected.has("ACCREDITATION")) return false;
  return true;
}

function AssignmentPicker({ title, emptyText, items, selectedIds, onToggle }: { title: string; emptyText: string; items: Array<{ id: string; label: string; helper: string }>; selectedIds: string[]; onToggle: (id: string) => void; }) {
  return (
    <div className="mt-5">
      <p className="text-sm font-semibold text-slate-800">{title}</p>
      {items.length ? <div className="mt-3 max-h-64 space-y-2 overflow-y-auto rounded-2xl border border-slate-200 p-3">{items.map((item) => <label key={item.id} className="flex cursor-pointer items-start gap-3 rounded-xl p-2 text-sm hover:bg-slate-50"><input className="mt-1" type="checkbox" checked={selectedIds.includes(item.id)} onChange={() => onToggle(item.id)} /><span><span className="font-medium text-slate-900">{item.label}</span><span className="block text-xs text-slate-500">{item.helper}</span></span></label>)}</div> : <p className="mt-2 rounded-2xl border border-dashed border-slate-300 p-3 text-sm text-slate-500">{emptyText}</p>}
    </div>
  );
}

function SubAdminCard({ profile, canEdit, canRemove, onEdit, onRemove }: { profile: SubAdminAccessProfile; canEdit: boolean; canRemove: boolean; onEdit: (profile: SubAdminAccessProfile) => void; onRemove: (profile: SubAdminAccessProfile) => void; }) {
  return (
    <article className="rounded-2xl border border-slate-200 p-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div>
          <h3 className="font-semibold text-slate-950">{profile.membership.user.full_name}</h3>
          <p className="text-sm text-slate-600">{profile.membership.user.email} · {profile.membership.designation || "No designation"}</p>
          <p className="mt-1 text-xs text-slate-500">Template: {profile.access_template_key.replaceAll("_", " ")} · Scope: {profile.page_scope.replaceAll("_", " ")}</p>
        </div>
        <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${profile.membership.status === "active" ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-600"}`}>{profile.membership.status}</span>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        {profile.area_keys.map((area) => <span key={area} className="rounded-full bg-blue-50 px-2.5 py-1 text-xs font-medium text-blue-700">{area.replaceAll("_", " ")}</span>)}
        {profile.can_review ? <span className="rounded-full bg-purple-50 px-2.5 py-1 text-xs font-medium text-purple-700">review</span> : null}
        {profile.can_publish ? <span className="rounded-full bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-700">publish</span> : null}
      </div>
      <div className="mt-3 grid gap-2 text-xs text-slate-600 md:grid-cols-2">
        <p>Assigned pages: {profile.assigned_pages.length ? profile.assigned_pages.map((page) => page.title).join(", ") : "None"}</p>
        <p>Assigned departments: {profile.assigned_departments.length ? profile.assigned_departments.map((department) => department.name).join(", ") : "None"}</p>
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        <button disabled={!canEdit} className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 disabled:cursor-not-allowed disabled:opacity-50" type="button" onClick={() => onEdit(profile)}>Edit</button>
        <button disabled={!canRemove} className="rounded-xl border border-red-200 px-3 py-1.5 text-xs font-semibold text-red-700 disabled:cursor-not-allowed disabled:opacity-50" type="button" onClick={() => onRemove(profile)}>Remove access</button>
      </div>
    </article>
  );
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="mt-4 block text-sm font-medium text-slate-700"><span className="mb-1 block">{label}</span>{children}</label>;
}

function Panel({ children }: { children: ReactNode }) {
  return <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">{children}</div>;
}

function MetricCard({ label, value, helper }: { label: string; value: string; helper: string }) {
  return <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm"><p className="text-sm font-medium text-slate-500">{label}</p><p className="mt-2 text-2xl font-bold text-slate-950">{value}</p><p className="mt-1 text-xs text-slate-500">{helper}</p></div>;
}

function MessageBox({ message }: { message: Exclude<Message, null> }) {
  return <div className={`mt-4 rounded-2xl border px-4 py-3 text-sm ${message.type === "success" ? "border-emerald-200 bg-emerald-50 text-emerald-700" : "border-red-200 bg-red-50 text-red-700"}`}>{message.text}</div>;
}

function EmptyState({ text }: { text: string }) {
  return <div className="rounded-2xl border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500">{text}</div>;
}

function upsertById<T extends { id: string }>(rows: T[], item: T): T[] {
  return rows.some((row) => row.id === item.id) ? rows.map((row) => row.id === item.id ? item : row) : [item, ...rows];
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Action failed.";
}
