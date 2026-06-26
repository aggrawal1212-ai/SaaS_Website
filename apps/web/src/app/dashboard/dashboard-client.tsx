"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError } from "../../lib/api-client";
import { canUseArea, filterDashboardAreas } from "../../lib/dashboard-access";
import { fetchCurrentUser, logout, setSelectedTenantSlug, changePassword, type CurrentUser } from "../../lib/auth";
import {
  DASHBOARD_AREAS,
  PLATFORM_INTERNAL_DASHBOARD_AREAS,
  PLATFORM_PRIMARY_DASHBOARD_AREAS,
  TENANT_ADVANCED_DASHBOARD_AREAS,
  type DashboardArea,
} from "../../lib/product-ux";

interface DashboardData {
  currentUser: CurrentUser;
}

const TENANT_AREA_GROUPS: Array<{ key: DashboardArea["group"]; title: string; eyebrow: string }> = [
  { key: "start", title: "Start", eyebrow: "Create structure" },
  { key: "build", title: "Build website", eyebrow: "Content and design" },
  { key: "govern", title: "Control access", eyebrow: "Review and delegation" },
];

export function DashboardClient() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [showChangePassword, setShowChangePassword] = useState(false);

  useEffect(() => {
    let isMounted = true;

    async function loadDashboard() {
      setLoading(true);
      setError(null);
      try {
        const currentUser = await fetchCurrentUser();
        if (isMounted) setData({ currentUser });
      } catch (err) {
        if (!isMounted) return;
        if (err instanceof ApiError) {
          setError(err.message);
          if (err.status === 401) window.location.href = "/auth/login";
        } else {
          setError("Dashboard service is unavailable. Please retry or contact the platform administrator.");
        }
      } finally {
        if (isMounted) setLoading(false);
      }
    }

    loadDashboard();
    return () => {
      isMounted = false;
    };
  }, []);

  async function handleLogout() {
    await logout();
    window.location.href = "/auth/login";
  }

  const institution = data?.currentUser.current_tenant ?? (data?.currentUser.memberships.length === 1 ? data.currentUser.memberships[0].tenant : null);
  const isPlatformWithoutTenant = Boolean(data?.currentUser.user.is_platform_staff && !institution);
  const visibleDashboardAreas = filterDashboardAreas(data?.currentUser ?? null, DASHBOARD_AREAS);
  const visibleAdvancedAreas = filterDashboardAreas(data?.currentUser ?? null, TENANT_ADVANCED_DASHBOARD_AREAS);

  if (loading) {
    return (
      <main className="mx-auto max-w-6xl px-6 py-10">
        <div className="rounded-[2rem] border border-white/80 bg-white/90 p-8 shadow-sm backdrop-blur">
          <p className="text-sm font-medium text-slate-600">Loading dashboard...</p>
        </div>
      </main>
    );
  }

  if (error || !data) {
    return (
      <main className="mx-auto max-w-4xl px-6 py-10">
        <div className="rounded-[2rem] border border-red-200 bg-red-50 p-8 text-red-800 shadow-sm">
          <h1 className="text-xl font-semibold">Dashboard could not load</h1>
          <p className="mt-2 text-sm">{error}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-red-700" href="/auth/login">
              Return to login
            </Link>
            <button className="rounded-xl bg-red-700 px-4 py-2 text-sm font-semibold text-white" onClick={() => window.location.reload()}>
              Retry
            </button>
          </div>
        </div>
      </main>
    );
  }

  if (isPlatformWithoutTenant) {
    return <PlatformOperationsDashboard currentUser={data.currentUser} onLogout={handleLogout} onChangePassword={() => setShowChangePassword(true)} />;
  }

  if (!institution) {
    return <NoTenantContextDashboard currentUser={data.currentUser} onLogout={handleLogout} onChangePassword={() => setShowChangePassword(true)} />;
  }

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="overflow-hidden rounded-[2rem] border border-white/80 bg-white shadow-xl shadow-slate-200/70">
        <div className="bg-gradient-to-br from-slate-950 via-blue-950 to-indigo-800 p-7 text-white">
          <div className="flex flex-col gap-5 md:flex-row md:items-center md:justify-between">
            <div>
              <p className="text-sm font-semibold uppercase tracking-[0.25em] text-blue-200">Institution dashboard</p>
              <h1 className="mt-3 text-3xl font-bold tracking-tight md:text-4xl">
                {institution.name}
              </h1>
              <p className="mt-2 text-sm text-blue-100">
                {data.currentUser.user.full_name} · {data.currentUser.user.email}
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <Link className="rounded-2xl bg-white px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-blue-50" href={`/${institution.slug}`}>
                Public website
              </Link>
              <Link className="rounded-2xl bg-blue-500 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-400" href="/dashboard/website">
                Continue editing
              </Link>
              {canUseArea(data.currentUser, { key: "start-website-shortcut", title: "Start Website", href: "/dashboard/website/setup", group: "start", description: "", nextStep: "", requiredAnyPermissions: ["website.configure"], hiddenForScopedSubAdmins: true }) ? (
                <Link className="rounded-2xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" href="/dashboard/website/setup">
                  Start Website
                </Link>
              ) : null}
              <button className="rounded-2xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" onClick={() => setShowChangePassword(true)}>
                Change Password
              </button>
              <button className="rounded-2xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" onClick={handleLogout}>
                Logout
              </button>
            </div>
          </div>
        </div>
      </header>

      <section className="mt-6 grid gap-4 md:grid-cols-3">
        {canUseArea(data.currentUser, { key: "website", title: "Website", href: "/dashboard/website", group: "build", description: "", nextStep: "", requiredAnyPermissions: ["website.view", "website.preview", "website.configure"] }) ? (
          <WorkspaceTile title="Continue website editing" body="Resume the saved sample website or blank structure, then edit pages, homepage, navigation, media, notices, documents and gallery items." href="/dashboard/website" action="Continue" />
        ) : null}
        {canUseArea(data.currentUser, { key: "content", title: "Content", href: "/dashboard/public-content", group: "build", description: "", nextStep: "", requiredAnyPermissions: ["website.pages.edit", "website.notices.manage", "website.documents.manage", "documents.upload", "gallery.manage"], subAdminAreaKeys: ["pages", "all_pages", "notices", "media", "gallery", "admissions_information", "compliance", "communication_gateway"] }) ? (
          <WorkspaceTile title="Content" body="Maintain pages, notices, documents and gallery items." href="/dashboard/public-content" action="Manage content" />
        ) : null}
        {canUseArea(data.currentUser, { key: "access", title: "Access", href: "/dashboard/users/sub-admins", group: "govern", description: "", nextStep: "", requiredAnyPermissions: ["users.view", "users.invite", "users.update"], hiddenForScopedSubAdmins: true }) ? (
          <WorkspaceTile title="Access" body="Assign scoped website work to approved staff users." href="/dashboard/users/sub-admins" action="Manage access" />
        ) : null}
      </section>

      <section className="mt-8 space-y-6">
        {TENANT_AREA_GROUPS.map((group) => {
          const areas = visibleDashboardAreas.filter((area) => area.group === group.key);
          if (!areas.length) return null;
          return (
            <div key={group.key}>
              <div className="flex flex-col gap-1 md:flex-row md:items-end md:justify-between">
                <div>
                  <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">{group.eyebrow}</p>
                  <h2 className="mt-1 text-2xl font-bold text-slate-950">{group.title}</h2>
                </div>
              </div>
              <div className="mt-4 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {areas.map((area) => <AreaCard key={area.key} area={area} />)}
              </div>
            </div>
          );
        })}
      </section>

      <section className="mt-8 rounded-[2rem] border border-white/80 bg-white/85 p-6 shadow-sm backdrop-blur">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="text-lg font-semibold text-slate-950">Additional tools</h2>
            <p className="mt-1 text-sm text-slate-500">Use these only when the standard website editors are not enough.</p>
          </div>
          <button className="rounded-2xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" type="button" onClick={() => setShowAdvanced((current) => !current)}>
            {showAdvanced ? "Hide tools" : "Show tools"}
          </button>
        </div>
        {showAdvanced ? (
          visibleAdvancedAreas.length ? (
            <div className="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
              {visibleAdvancedAreas.map((area) => <AreaCard key={area.key} area={area} compact />)}
            </div>
          ) : (
            <p className="mt-5 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-600">No additional tools are available for this login.</p>
          )
        ) : null}
      </section>

      {showChangePassword ? (
        <ChangePasswordModal onClose={() => setShowChangePassword(false)} />
      ) : null}
    </main>
  );
}

function PlatformOperationsDashboard({ currentUser, onLogout, onChangePassword }: { currentUser: CurrentUser; onLogout: () => void; onChangePassword: () => void }) {
  const [showInternalTools, setShowInternalTools] = useState(false);

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="overflow-hidden rounded-[2rem] border border-indigo-100 bg-white shadow-xl shadow-indigo-100/60">
        <div className="bg-gradient-to-br from-indigo-900 via-blue-900 to-slate-950 p-7 text-white">
          <div className="flex flex-col gap-5 md:flex-row md:items-center md:justify-between">
            <div>
              <p className="text-sm font-semibold uppercase tracking-[0.25em] text-indigo-200">Platform dashboard</p>
              <h1 className="mt-3 text-3xl font-bold tracking-tight md:text-4xl">Institution access</h1>
              <p className="mt-2 max-w-3xl text-sm leading-6 text-indigo-100">
                {currentUser.user.full_name} · {currentUser.user.email}
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <button className="rounded-2xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" onClick={onChangePassword}>
                Change Password
              </button>
              <button className="rounded-2xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" onClick={onLogout}>
                Logout
              </button>
            </div>
          </div>
        </div>
      </header>

      <section className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {PLATFORM_PRIMARY_DASHBOARD_AREAS.map((area) => <AreaCard key={area.key} area={area} />)}
      </section>

      <section className="mt-8 rounded-[2rem] border border-white/80 bg-white/85 p-6 shadow-sm backdrop-blur">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="text-lg font-semibold text-slate-950">Internal platform tools</h2>
            <p className="mt-1 text-sm text-slate-500">Operational pages for platform staff.</p>
          </div>
          <button className="rounded-2xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:border-indigo-400 hover:text-indigo-700" type="button" onClick={() => setShowInternalTools((current) => !current)}>
            {showInternalTools ? "Hide tools" : "Show tools"}
          </button>
        </div>
        {showInternalTools ? (
          <div className="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {PLATFORM_INTERNAL_DASHBOARD_AREAS.map((area) => <AreaCard key={area.key} area={area} compact />)}
          </div>
        ) : null}
      </section>
    </main>
  );
}

function NoTenantContextDashboard({ currentUser, onLogout, onChangePassword }: { currentUser: CurrentUser; onLogout: () => void; onChangePassword: () => void }) {
  const memberships = currentUser.memberships || [];

  function openInstitution(slug: string) {
    setSelectedTenantSlug(slug);
    window.location.href = "/dashboard";
  }

  return (
    <main className="mx-auto max-w-5xl px-6 py-10">
      <div className="rounded-[2rem] border border-amber-200 bg-amber-50 p-8 text-amber-950 shadow-sm">
        <p className="text-sm font-semibold uppercase tracking-wide text-amber-700">Institution access required</p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight">Choose an institution dashboard</h1>
        <p className="mt-3 text-sm leading-6 text-amber-900">
          {currentUser.user.full_name} · {currentUser.user.email}
        </p>
        {memberships.length ? (
          <div className="mt-6 grid gap-3 md:grid-cols-2">
            {memberships.map((item) => (
              <button
                key={item.tenant.slug}
                type="button"
                className="rounded-2xl border border-amber-200 bg-white p-4 text-left shadow-sm hover:border-amber-400 hover:bg-amber-100"
                onClick={() => openInstitution(item.tenant.slug)}
              >
                <span className="block text-base font-semibold text-amber-950">{item.tenant.name}</span>
                <span className="mt-1 block text-sm text-amber-800">/{item.tenant.slug} · {item.membership.designation || item.membership.membership_type}</span>
                <span className="mt-3 block text-sm font-semibold text-amber-900">Open dashboard →</span>
              </button>
            ))}
          </div>
        ) : (
          <p className="mt-4 rounded-2xl border border-amber-200 bg-white/80 p-4 text-sm text-amber-900">
            This login is active but it is not linked to an institution yet. Ask the platform superuser to assign this user as a master admin or staff member.
          </p>
        )}
        <div className="mt-6 flex flex-wrap gap-3">
          <Link className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-amber-900 ring-1 ring-amber-200 hover:bg-amber-100" href="/auth/login">
            Sign in with another account
          </Link>
          <button className="rounded-xl border border-amber-300 px-4 py-2 text-sm font-semibold text-amber-900 hover:bg-amber-100" onClick={onChangePassword}>
            Change Password
          </button>
          <button className="rounded-xl border border-amber-300 px-4 py-2 text-sm font-semibold text-amber-900 hover:bg-amber-100" onClick={onLogout}>
            Logout
          </button>
        </div>
      </div>
    </main>
  );
}

function WorkspaceTile({ title, body, href, action }: { title: string; body: string; href: string; action: string }) {
  return (
    <Link className="group rounded-[2rem] border border-white/80 bg-white/85 p-6 shadow-sm backdrop-blur hover:-translate-y-0.5 hover:shadow-md" href={href}>
      <h2 className="text-lg font-semibold text-slate-950 group-hover:text-blue-800">{title}</h2>
      <p className="mt-2 text-sm leading-6 text-slate-600">{body}</p>
      <p className="mt-4 text-sm font-semibold text-blue-700">{action} →</p>
    </Link>
  );
}

function AreaCard({ area, compact = false }: { area: DashboardArea; compact?: boolean }) {
  return (
    <Link className={`group rounded-[2rem] border p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-blue-300 hover:shadow-md ${area.primary ? "border-blue-200 bg-blue-50/90" : "border-white/80 bg-white/85 backdrop-blur"}`} href={area.href}>
      <div className="flex min-h-full flex-col">
        <h3 className="text-lg font-semibold text-slate-950 group-hover:text-blue-800">{area.title}</h3>
        <p className={`mt-2 flex-1 text-sm leading-6 text-slate-600 ${compact ? "line-clamp-3" : ""}`}>{area.description}</p>
        <p className="mt-4 text-sm font-semibold text-blue-700">Open →</p>
      </div>
    </Link>
  );
}

function ChangePasswordModal({ onClose }: { onClose: () => void }) {
  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!oldPassword) {
      setError("Please enter your current password.");
      return;
    }
    if (!newPassword || newPassword.length < 8) {
      setError("New password must be at least 8 characters long.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New passwords do not match.");
      return;
    }

    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      await changePassword(oldPassword, newPassword);
      setSuccess("Password updated successfully! Bumping session, logging out other devices...");
      setOldPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setTimeout(() => {
        onClose();
      }, 2000);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to change password.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-sm">
      <div className="w-full max-w-md overflow-hidden rounded-[2rem] border border-white/20 bg-white/90 p-6 shadow-2xl backdrop-blur-md">
        <h2 className="text-xl font-bold text-slate-900">Change Password</h2>
        <p className="mt-1 text-xs text-slate-500">Update your account password securely. All other active sessions will be logged out.</p>

        <form className="mt-4 space-y-4" onSubmit={handleSave}>
          <label className="block text-sm font-medium text-slate-700">
            Current Password
            <input
              className="mt-1 w-full rounded-2xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              type="password"
              value={oldPassword}
              onChange={(e) => setOldPassword(e.target.value)}
              required
            />
          </label>
          <label className="block text-sm font-medium text-slate-700">
            New Password (minimum 8 characters)
            <input
              className="mt-1 w-full rounded-2xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              required
            />
          </label>
          <label className="block text-sm font-medium text-slate-700">
            Confirm New Password
            <input
              className="mt-1 w-full rounded-2xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
            />
          </label>

          {error ? <p className="text-xs font-semibold text-red-600">{error}</p> : null}
          {success ? <p className="text-xs font-semibold text-emerald-700">{success}</p> : null}

          <div className="flex justify-end gap-2 mt-6">
            <button
              type="button"
              className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
              onClick={onClose}
              disabled={saving}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:bg-slate-400"
              disabled={saving}
            >
              {saving ? "Updating..." : "Update Password"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

