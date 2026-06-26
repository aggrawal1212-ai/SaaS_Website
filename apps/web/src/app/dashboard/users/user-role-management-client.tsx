"use client";

import Link from "next/link";
import { type FormEvent, type ReactNode, useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../lib/api-client";
import { fetchCurrentUser, type CurrentUser } from "../../../lib/auth";
import { hasPermission } from "../../../lib/permissions";
import { StatusBadge } from "../../../components/StatusBadge";
import {
  createRole,
  createTenantUser,
  deleteRole,
  fetchPermissions,
  fetchRoles,
  fetchTenantUsers,
  removeTenantUser,
  updateRole,
  updateTenantUser,
  type MembershipPayload,
  type MembershipStatus,
  type MembershipType,
  type PermissionItem,
  type RoleItem,
  type RolePayload,
  type RoleScope,
  type TenantUserMembership,
} from "../../../lib/user-role-admin";

type ActiveTab = "users" | "roles" | "permissions";
type Message = { type: "success" | "error"; text: string } | null;

const EMPTY_USER_FORM: Required<Pick<MembershipPayload, "email" | "full_name" | "phone" | "password" | "status" | "designation" | "membership_type">> & { role_codes: string[] } = {
  email: "",
  full_name: "",
  phone: "",
  password: "",
  status: "active",
  designation: "",
  membership_type: "staff",
  role_codes: [],
};

const EMPTY_ROLE_FORM: RolePayload = {
  code: "",
  name: "",
  scope: "tenant",
  permission_codes: [],
};

const MEMBERSHIP_STATUSES: Array<{ value: MembershipStatus; label: string }> = [
  { value: "active", label: "Active" },
  { value: "invited", label: "Invited" },
  { value: "suspended", label: "Suspended" },
  { value: "removed", label: "Removed" },
];

const MEMBERSHIP_TYPES: Array<{ value: MembershipType; label: string }> = [
  { value: "admin", label: "Admin" },
  { value: "staff", label: "Staff" },
  { value: "faculty", label: "Faculty" },
  { value: "student", label: "Student" },
  { value: "applicant", label: "Applicant" },
  { value: "support", label: "Support" },
  { value: "other", label: "Other" },
];

const INPUT_CLASS = "w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 outline-none focus:border-blue-500 disabled:cursor-not-allowed disabled:bg-slate-100";

const ROLE_SCOPES: Array<{ value: RoleScope; label: string }> = [
  { value: "tenant", label: "Tenant" },
  { value: "department", label: "Department" },
  { value: "own", label: "Own profile" },
];

export function UserRoleManagementClient() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("users");
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null);
  const [memberships, setMemberships] = useState<TenantUserMembership[]>([]);
  const [roles, setRoles] = useState<RoleItem[]>([]);
  const [permissions, setPermissions] = useState<PermissionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<Message>(null);
  const [userSearch, setUserSearch] = useState("");
  const [roleSearch, setRoleSearch] = useState("");
  const [permissionSearch, setPermissionSearch] = useState("");

  const [editingMembershipId, setEditingMembershipId] = useState<string | null>(null);
  const [userForm, setUserForm] = useState(EMPTY_USER_FORM);

  const [editingRoleId, setEditingRoleId] = useState<string | null>(null);
  const [roleForm, setRoleForm] = useState<RolePayload>(EMPTY_ROLE_FORM);

  const tenant = currentUser?.current_tenant ?? currentUser?.memberships[0]?.tenant ?? null;
  const canViewUsers = hasPermission(currentUser, "users.view");
  const canInviteUsers = hasPermission(currentUser, "users.invite");
  const canUpdateUsers = hasPermission(currentUser, "users.update");
  const canSuspendUsers = hasPermission(currentUser, "users.suspend");
  const canViewRoles = hasPermission(currentUser, "roles.view");
  const canManageRoles = hasPermission(currentUser, "roles.manage");

  const roleOptions = useMemo(
    () => [...roles].sort((a, b) => a.code.localeCompare(b.code)),
    [roles],
  );

  const filteredMemberships = useMemo(() => {
    const query = userSearch.trim().toLowerCase();
    return memberships.filter((membership) => {
      if (!query) return true;
      return [
        membership.user.full_name,
        membership.user.email,
        membership.designation,
        membership.membership_type,
        membership.status,
        membership.roles.join(" "),
      ].some((value) => value.toLowerCase().includes(query));
    });
  }, [memberships, userSearch]);

  const filteredRoles = useMemo(() => {
    const query = roleSearch.trim().toLowerCase();
    return roles.filter((role) => {
      if (!query) return true;
      return [role.code, role.name, role.scope, role.permissions.join(" ")].some((value) => value.toLowerCase().includes(query));
    });
  }, [roles, roleSearch]);

  const permissionGroups = useMemo(() => {
    const query = permissionSearch.trim().toLowerCase();
    const visible = permissions.filter((permission) => {
      if (!query) return true;
      return [permission.code, permission.name, permission.module_code, permission.description].some((value) => value.toLowerCase().includes(query));
    });
    return visible.reduce<Record<string, PermissionItem[]>>((groups, permission) => {
      const key = permission.module_code || "general";
      groups[key] = groups[key] ?? [];
      groups[key].push(permission);
      return groups;
    }, {});
  }, [permissions, permissionSearch]);

  useEffect(() => {
    let mounted = true;
    async function load() {
      setLoading(true);
      setMessage(null);
      try {
        const user = await fetchCurrentUser();
        const [userRows, roleRows, permissionRows] = await Promise.all([
          user.permissions.includes("users.view") ? fetchTenantUsers() : Promise.resolve([]),
          user.permissions.includes("roles.view") ? fetchRoles() : Promise.resolve([]),
          user.permissions.includes("roles.view") ? fetchPermissions() : Promise.resolve([]),
        ]);
        if (!mounted) return;
        setCurrentUser(user);
        setMemberships(userRows);
        setRoles(roleRows);
        setPermissions(permissionRows);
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
    return () => {
      mounted = false;
    };
  }, []);

  function resetUserForm() {
    setEditingMembershipId(null);
    setUserForm(EMPTY_USER_FORM);
  }

  function resetRoleForm() {
    setEditingRoleId(null);
    setRoleForm(EMPTY_ROLE_FORM);
  }

  function editMembership(membership: TenantUserMembership) {
    setActiveTab("users");
    setEditingMembershipId(membership.id);
    setUserForm({
      email: membership.user.email,
      full_name: membership.user.full_name,
      phone: membership.user.phone ?? "",
      password: "",
      status: membership.status,
      designation: membership.designation,
      membership_type: membership.membership_type,
      role_codes: membership.roles,
    });
    setMessage(null);
  }

  function editRole(role: RoleItem) {
    if (role.is_system_role) {
      setMessage({ type: "error", text: "System roles are read-only. Create a custom role to edit permissions." });
      return;
    }
    setActiveTab("roles");
    setEditingRoleId(role.id);
    setRoleForm({
      code: role.code,
      name: role.name,
      scope: role.scope === "platform" ? "tenant" : role.scope,
      permission_codes: role.permissions,
    });
    setMessage(null);
  }

  async function handleUserSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editingMembershipId && !canInviteUsers) {
      setMessage({ type: "error", text: "You do not have permission to invite users." });
      return;
    }
    if (editingMembershipId && !canUpdateUsers) {
      setMessage({ type: "error", text: "You do not have permission to update users." });
      return;
    }
    setSaving(true);
    setMessage(null);
    try {
      const payload = cleanMembershipPayload(userForm, Boolean(editingMembershipId));
      const saved = editingMembershipId
        ? await updateTenantUser(editingMembershipId, payload)
        : await createTenantUser(payload);
      setMemberships((current) => upsertById(current, saved));
      resetUserForm();
      setMessage({ type: "success", text: `User membership ${editingMembershipId ? "updated" : "created"}.` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function handleRemoveMembership(membership: TenantUserMembership) {
    if (!canSuspendUsers) {
      setMessage({ type: "error", text: "You do not have permission to suspend or remove users." });
      return;
    }
    const confirmed = window.confirm(`Mark ${membership.user.email} as removed from this tenant?`);
    if (!confirmed) return;
    setSaving(true);
    setMessage(null);
    try {
      await removeTenantUser(membership.id);
      setMemberships((current) => current.map((row) => row.id === membership.id ? { ...row, status: "removed" } : row));
      setMessage({ type: "success", text: "Tenant membership marked as removed." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function handleRoleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canManageRoles) {
      setMessage({ type: "error", text: "You do not have permission to manage roles." });
      return;
    }
    setSaving(true);
    setMessage(null);
    try {
      const payload: RolePayload = {
        code: normalizeRoleCode(roleForm.code),
        name: roleForm.name.trim(),
        scope: roleForm.scope,
        permission_codes: roleForm.permission_codes,
      };
      const saved = editingRoleId
        ? await updateRole(editingRoleId, payload)
        : await createRole(payload);
      setRoles((current) => upsertById(current, saved));
      resetRoleForm();
      setMessage({ type: "success", text: `Custom role ${editingRoleId ? "updated" : "created"}.` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function handleDeleteRole(role: RoleItem) {
    if (role.is_system_role) {
      setMessage({ type: "error", text: "System roles cannot be deleted." });
      return;
    }
    const confirmed = window.confirm(`Delete custom role ${role.code}? Existing memberships will lose this role.`);
    if (!confirmed) return;
    setSaving(true);
    setMessage(null);
    try {
      await deleteRole(role.id);
      setRoles((current) => current.filter((item) => item.id !== role.id));
      setMemberships((current) => current.map((membership) => ({
        ...membership,
        roles: membership.roles.filter((code) => code !== role.code),
      })));
      setMessage({ type: "success", text: "Custom role deleted." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  function toggleUserRole(code: string) {
    setUserForm((current) => ({
      ...current,
      role_codes: current.role_codes.includes(code)
        ? current.role_codes.filter((item) => item !== code)
        : [...current.role_codes, code],
    }));
  }

  function toggleRolePermission(code: string) {
    setRoleForm((current) => ({
      ...current,
      permission_codes: current.permission_codes.includes(code)
        ? current.permission_codes.filter((item) => item !== code)
        : [...current.permission_codes, code],
    }));
  }

  if (loading) {
    return (
      <main className="mx-auto max-w-6xl px-6 py-10">
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm">
          <p className="text-sm font-medium text-slate-600">Loading users, roles, and permissions...</p>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">User and role management</p>
            <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">{tenant?.name ?? "Tenant"}</h1>
            <p className="mt-2 max-w-3xl text-sm text-slate-600">
              Manage tenant memberships, assign system/custom roles, and create institution-specific roles without changing platform-wide access defaults.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard">
              Dashboard
            </Link>
            <Link className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800" href="/dashboard/users/sub-admins">
              Sub-admin access
            </Link>
            <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard/site-settings">
              Site settings
            </Link>
          </div>
        </div>
        {message ? <MessageBox message={message} /> : null}
      </header>

      <section className="mt-6 grid gap-4 md:grid-cols-4">
        <MetricCard label="Institution users" value={String(memberships.length)} helper={`${memberships.filter((item) => item.status === "active").length} active`} />
        <MetricCard label="Roles" value={String(roles.length)} helper={`${roles.filter((item) => !item.is_system_role).length} custom`} />
        <MetricCard label="Permissions" value={String(permissions.length)} helper="Platform catalog" />
        <MetricCard label="Admin access" value={canUpdateUsers ? "Editable" : "Read-only"} helper="Based on your assigned access" />
      </section>

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-3 shadow-sm">
        <div className="grid gap-2 md:grid-cols-3">
          <TabButton active={activeTab === "users"} onClick={() => setActiveTab("users")} title="Users" helper="Memberships and role assignment" />
          <TabButton active={activeTab === "roles"} onClick={() => setActiveTab("roles")} title="Roles" helper="System roles and custom institution roles" />
          <TabButton active={activeTab === "permissions"} onClick={() => setActiveTab("permissions")} title="Permissions" helper="Read-only permission catalog" />
        </div>
      </section>

      {activeTab === "users" ? (
        <section className="mt-6 grid gap-6 xl:grid-cols-[0.9fr_1.1fr]">
          <UserFormCard
            canSave={editingMembershipId ? canUpdateUsers : canInviteUsers}
            editing={Boolean(editingMembershipId)}
            form={userForm}
            roleOptions={roleOptions}
            saving={saving}
            onCancel={resetUserForm}
            onChange={setUserForm}
            onSubmit={handleUserSubmit}
            onToggleRole={toggleUserRole}
          />
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
              <div>
                <h2 className="text-xl font-semibold text-slate-950">Institution users</h2>
                <p className="mt-1 text-sm text-slate-600">Only users belonging to the current institution are listed.</p>
              </div>
              <input
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
                placeholder="Search users..."
                value={userSearch}
                onChange={(event) => setUserSearch(event.target.value)}
              />
            </div>
            {!canViewUsers ? (
              <EmptyState text="You do not have permission to view institution users." />
            ) : (
              <div className="mt-5 space-y-3">
                {filteredMemberships.length ? filteredMemberships.map((membership) => (
                  <MembershipCard
                    key={membership.id}
                    membership={membership}
                    canEdit={canUpdateUsers}
                    canRemove={canSuspendUsers}
                    onEdit={editMembership}
                    onRemove={handleRemoveMembership}
                  />
                )) : <EmptyState text="No matching institution users found." />}
              </div>
            )}
          </div>
        </section>
      ) : null}

      {activeTab === "roles" ? (
        <section className="mt-6 grid gap-6 xl:grid-cols-[0.9fr_1.1fr]">
          <RoleFormCard
            canSave={canManageRoles}
            editing={Boolean(editingRoleId)}
            form={roleForm}
            permissionGroups={permissionGroups}
            saving={saving}
            onCancel={resetRoleForm}
            onChange={setRoleForm}
            onSubmit={handleRoleSubmit}
            onTogglePermission={toggleRolePermission}
          />
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
              <div>
                <h2 className="text-xl font-semibold text-slate-950">Available roles</h2>
                <p className="mt-1 text-sm text-slate-600">System roles are read-only. Institution custom roles are editable.</p>
              </div>
              <input
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
                placeholder="Search roles..."
                value={roleSearch}
                onChange={(event) => setRoleSearch(event.target.value)}
              />
            </div>
            {!canViewRoles ? (
              <EmptyState text="You do not have permission to view roles." />
            ) : (
              <div className="mt-5 space-y-3">
                {filteredRoles.length ? filteredRoles.map((role) => (
                  <RoleCard
                    key={role.id}
                    role={role}
                    canManage={canManageRoles}
                    onEdit={editRole}
                    onDelete={handleDeleteRole}
                  />
                )) : <EmptyState text="No matching roles found." />}
              </div>
            )}
          </div>
        </section>
      ) : null}

      {activeTab === "permissions" ? (
        <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-xl font-semibold text-slate-950">Permission catalog</h2>
              <p className="mt-1 text-sm text-slate-600">These backend permission codes control both dashboard actions and API enforcement.</p>
            </div>
            <input
              className="rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-blue-500"
              placeholder="Search permissions..."
              value={permissionSearch}
              onChange={(event) => setPermissionSearch(event.target.value)}
            />
          </div>
          <PermissionCatalog groups={permissionGroups} />
        </section>
      ) : null}
    </main>
  );
}

function UserFormCard({
  canSave,
  editing,
  form,
  roleOptions,
  saving,
  onCancel,
  onChange,
  onSubmit,
  onToggleRole,
}: {
  canSave: boolean;
  editing: boolean;
  form: typeof EMPTY_USER_FORM;
  roleOptions: RoleItem[];
  saving: boolean;
  onCancel: () => void;
  onChange: (value: typeof EMPTY_USER_FORM) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  onToggleRole: (code: string) => void;
}) {
  return (
    <form className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm" onSubmit={onSubmit}>
      <h2 className="text-xl font-semibold text-slate-950">{editing ? "Edit institution user" : "Add institution user"}</h2>
      <p className="mt-1 text-sm text-slate-600">Create or update the person, institution membership and role assignment in one place.</p>

      <div className="mt-5 grid gap-4 md:grid-cols-2">
        <Field label="Email">
          <input className={INPUT_CLASS} required={!editing} type="email" value={form.email} onChange={(event) => onChange({ ...form, email: event.target.value })} />
        </Field>
        <Field label="Full name">
          <input className={INPUT_CLASS} required={!editing} value={form.full_name} onChange={(event) => onChange({ ...form, full_name: event.target.value })} />
        </Field>
        <Field label="Phone">
          <input className={INPUT_CLASS} value={form.phone} onChange={(event) => onChange({ ...form, phone: event.target.value })} />
        </Field>
        <Field label={editing ? "New password (optional)" : "Password (optional for local invite)"}>
          <input className={INPUT_CLASS} minLength={8} type="password" value={form.password} onChange={(event) => onChange({ ...form, password: event.target.value })} />
        </Field>
        <Field label="Status">
          <select className={INPUT_CLASS} value={form.status} onChange={(event) => onChange({ ...form, status: event.target.value as MembershipStatus })}>
            {MEMBERSHIP_STATUSES.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
          </select>
        </Field>
        <Field label="Membership type">
          <select className={INPUT_CLASS} value={form.membership_type} onChange={(event) => onChange({ ...form, membership_type: event.target.value as MembershipType })}>
            {MEMBERSHIP_TYPES.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
          </select>
        </Field>
      </div>

      <Field label="Designation" className="mt-4">
        <input className={INPUT_CLASS} value={form.designation} onChange={(event) => onChange({ ...form, designation: event.target.value })} />
      </Field>

      <div className="mt-5">
        <p className="text-sm font-semibold text-slate-800">Assigned roles</p>
        <div className="mt-3 grid gap-2 md:grid-cols-2">
          {roleOptions.map((role) => (
            <label key={role.id} className="flex cursor-pointer items-start gap-3 rounded-2xl border border-slate-200 p-3 text-sm hover:border-blue-300">
              <input className="mt-1" type="checkbox" checked={form.role_codes.includes(role.code)} onChange={() => onToggleRole(role.code)} />
              <span>
                <span className="font-semibold text-slate-900">{role.name}</span>
                <span className="mt-1 block text-xs text-slate-500">{role.code} · {role.is_system_role ? "system" : "custom"}</span>
              </span>
            </label>
          ))}
        </div>
      </div>

      <div className="mt-6 flex flex-wrap gap-3">
        <button disabled={!canSave || saving} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:bg-slate-300" type="submit">
          {saving ? "Saving..." : editing ? "Update user" : "Create user"}
        </button>
        {editing ? (
          <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700" type="button" onClick={onCancel}>
            Cancel edit
          </button>
        ) : null}
      </div>
      {!canSave ? <p className="mt-3 text-xs text-amber-700">Your current role does not allow saving this user form.</p> : null}
    </form>
  );
}

function RoleFormCard({
  canSave,
  editing,
  form,
  permissionGroups,
  saving,
  onCancel,
  onChange,
  onSubmit,
  onTogglePermission,
}: {
  canSave: boolean;
  editing: boolean;
  form: RolePayload;
  permissionGroups: Record<string, PermissionItem[]>;
  saving: boolean;
  onCancel: () => void;
  onChange: (value: RolePayload) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  onTogglePermission: (code: string) => void;
}) {
  return (
    <form className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm" onSubmit={onSubmit}>
      <h2 className="text-xl font-semibold text-slate-950">{editing ? "Edit custom role" : "Create custom role"}</h2>
      <p className="mt-1 text-sm text-slate-600">Use custom roles for institution-specific working styles without modifying system roles.</p>

      <div className="mt-5 grid gap-4 md:grid-cols-2">
        <Field label="Role code">
          <input className={INPUT_CLASS} disabled={editing} required value={form.code} onChange={(event) => onChange({ ...form, code: event.target.value })} />
        </Field>
        <Field label="Role name">
          <input className={INPUT_CLASS} required value={form.name} onChange={(event) => onChange({ ...form, name: event.target.value })} />
        </Field>
        <Field label="Scope">
          <select className={INPUT_CLASS} value={form.scope} onChange={(event) => onChange({ ...form, scope: event.target.value as RoleScope })}>
            {ROLE_SCOPES.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
          </select>
        </Field>
      </div>

      <div className="mt-5 max-h-[540px] space-y-4 overflow-y-auto rounded-2xl border border-slate-200 p-4">
        {Object.entries(permissionGroups).map(([moduleCode, items]) => (
          <div key={moduleCode}>
            <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">{moduleCode}</h3>
            <div className="mt-2 space-y-2">
              {items.map((permission) => (
                <label key={permission.id} className="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 p-3 text-sm hover:border-blue-300">
                  <input className="mt-1" type="checkbox" checked={form.permission_codes.includes(permission.code)} onChange={() => onTogglePermission(permission.code)} />
                  <span>
                    <span className="font-semibold text-slate-900">{permission.code}</span>
                    <span className="mt-1 block text-xs text-slate-500">{permission.name}</span>
                  </span>
                </label>
              ))}
            </div>
          </div>
        ))}
      </div>

      <div className="mt-6 flex flex-wrap gap-3">
        <button disabled={!canSave || saving} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:bg-slate-300" type="submit">
          {saving ? "Saving..." : editing ? "Update role" : "Create role"}
        </button>
        {editing ? (
          <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700" type="button" onClick={onCancel}>
            Cancel edit
          </button>
        ) : null}
      </div>
      {!canSave ? <p className="mt-3 text-xs text-amber-700">Your current role does not allow custom role management.</p> : null}
    </form>
  );
}

function MembershipCard({
  membership,
  canEdit,
  canRemove,
  onEdit,
  onRemove,
}: {
  membership: TenantUserMembership;
  canEdit: boolean;
  canRemove: boolean;
  onEdit: (membership: TenantUserMembership) => void;
  onRemove: (membership: TenantUserMembership) => void;
}) {
  return (
    <div className="rounded-2xl border border-slate-200 p-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-semibold text-slate-950">{membership.user.full_name}</h3>
            <StatusBadge value={membership.status} />
          </div>
          <p className="mt-1 text-sm text-slate-600">{membership.user.email}</p>
          <p className="mt-1 text-sm text-slate-500">{membership.designation || "No designation"} · {membership.membership_type}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            {membership.roles.length ? membership.roles.map((role) => (
              <span key={role} className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700">{role}</span>
            )) : <span className="rounded-full bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-700">No role assigned</span>}
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <button disabled={!canEdit} className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 disabled:cursor-not-allowed disabled:opacity-50" type="button" onClick={() => onEdit(membership)}>
            Edit
          </button>
          <button disabled={!canRemove || membership.status === "removed"} className="rounded-xl border border-red-200 px-3 py-2 text-sm font-semibold text-red-700 disabled:cursor-not-allowed disabled:opacity-50" type="button" onClick={() => onRemove(membership)}>
            Remove
          </button>
        </div>
      </div>
    </div>
  );
}

function RoleCard({
  role,
  canManage,
  onEdit,
  onDelete,
}: {
  role: RoleItem;
  canManage: boolean;
  onEdit: (role: RoleItem) => void;
  onDelete: (role: RoleItem) => void;
}) {
  return (
    <div className="rounded-2xl border border-slate-200 p-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-semibold text-slate-950">{role.name}</h3>
            <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700">{role.scope}</span>
            <span className="rounded-full bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-700">{role.is_system_role ? "system" : "custom"}</span>
          </div>
          <p className="mt-1 text-sm font-mono text-slate-600">{role.code}</p>
          <p className="mt-2 text-sm text-slate-500">{role.permissions.length} permissions assigned.</p>
          <div className="mt-3 flex max-h-24 flex-wrap gap-2 overflow-hidden">
            {role.permissions.slice(0, 12).map((permission) => (
              <span key={permission} className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700">{permission}</span>
            ))}
            {role.permissions.length > 12 ? <span className="rounded-full bg-slate-50 px-2.5 py-1 text-xs text-slate-500">+{role.permissions.length - 12} more</span> : null}
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <button disabled={!canManage || role.is_system_role} className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 disabled:cursor-not-allowed disabled:opacity-50" type="button" onClick={() => onEdit(role)}>
            Edit
          </button>
          <button disabled={!canManage || role.is_system_role} className="rounded-xl border border-red-200 px-3 py-2 text-sm font-semibold text-red-700 disabled:cursor-not-allowed disabled:opacity-50" type="button" onClick={() => onDelete(role)}>
            Delete
          </button>
        </div>
      </div>
    </div>
  );
}

function PermissionCatalog({ groups }: { groups: Record<string, PermissionItem[]> }) {
  const entries = Object.entries(groups).sort(([a], [b]) => a.localeCompare(b));
  if (!entries.length) return <EmptyState text="No matching permissions found." />;
  return (
    <div className="mt-5 grid gap-5 lg:grid-cols-2">
      {entries.map(([moduleCode, items]) => (
        <div className="rounded-2xl border border-slate-200 p-4" key={moduleCode}>
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">{moduleCode}</h3>
          <div className="mt-3 space-y-3">
            {items.map((permission) => (
              <div key={permission.id} className="rounded-xl bg-slate-50 p-3">
                <p className="font-mono text-sm font-semibold text-slate-900">{permission.code}</p>
                <p className="mt-1 text-sm text-slate-600">{permission.name}</p>
                {permission.description ? <p className="mt-1 text-xs text-slate-500">{permission.description}</p> : null}
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function Field({ label, children, className = "" }: { label: string; children: ReactNode; className?: string }) {
  return (
    <label className={`block ${className}`}>
      <span className="text-sm font-semibold text-slate-700">{label}</span>
      <span className="mt-1 block">{children}</span>
    </label>
  );
}

function MetricCard({ label, value, helper }: { label: string; value: string; helper: string }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-3 text-2xl font-bold text-slate-950">{value}</p>
      <p className="mt-1 text-sm text-slate-500">{helper}</p>
    </div>
  );
}

function TabButton({ active, title, helper, onClick }: { active: boolean; title: string; helper: string; onClick: () => void }) {
  return (
    <button className={`rounded-2xl px-4 py-3 text-left ${active ? "bg-blue-700 text-white" : "bg-white text-slate-700 hover:bg-slate-50"}`} type="button" onClick={onClick}>
      <span className="block font-semibold">{title}</span>
      <span className={`mt-1 block text-xs ${active ? "text-blue-100" : "text-slate-500"}`}>{helper}</span>
    </button>
  );
}

function MessageBox({ message }: { message: Exclude<Message, null> }) {
  const classes = message.type === "success"
    ? "border-emerald-200 bg-emerald-50 text-emerald-800"
    : "border-red-200 bg-red-50 text-red-800";
  return <p className={`mt-4 rounded-2xl border px-4 py-3 text-sm ${classes}`}>{message.text}</p>;
}

function EmptyState({ text }: { text: string }) {
  return <p className="mt-5 rounded-2xl border border-dashed border-slate-300 p-5 text-sm text-slate-500">{text}</p>;
}

function cleanMembershipPayload(form: typeof EMPTY_USER_FORM, editing: boolean): MembershipPayload {
  const payload: MembershipPayload = {
    status: form.status,
    designation: form.designation.trim(),
    membership_type: form.membership_type,
    role_codes: form.role_codes,
  };
  if (!editing || form.email.trim()) payload.email = form.email.trim().toLowerCase();
  if (!editing || form.full_name.trim()) payload.full_name = form.full_name.trim();
  if (form.phone.trim()) payload.phone = form.phone.trim();
  if (form.password.trim()) payload.password = form.password;
  return payload;
}

function normalizeRoleCode(value: string): string {
  return value.trim().toUpperCase().replace(/\s+/g, "_");
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Request failed.";
}

function upsertById<T extends { id: string }>(items: T[], saved: T): T[] {
  const exists = items.some((item) => item.id === saved.id);
  if (!exists) return [saved, ...items];
  return items.map((item) => item.id === saved.id ? saved : item);
}
