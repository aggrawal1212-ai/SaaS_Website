"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { ApiError } from "../lib/api-client";
import { fetchCurrentUser, type CurrentUser } from "../lib/auth";
import { accessAllowed, findRouteRule } from "../lib/dashboard-access";

interface RouteScopeGuardProps {
  children: ReactNode;
  mode: "platform" | "tenant";
  title?: string;
}

function tenantFromUser(user: CurrentUser | null) {
  if (!user) return null;
  if (user.current_tenant) return user.current_tenant;
  return user.memberships.length === 1 ? user.memberships[0].tenant : null;
}

export function RouteScopeGuard({ children, mode, title }: RouteScopeGuardProps) {
  const pathname = usePathname();
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;

    async function loadUser() {
      setLoading(true);
      setError(null);
      try {
        const user = await fetchCurrentUser();
        if (mounted) setCurrentUser(user);
      } catch (err) {
        if (!mounted) return;
        if (err instanceof ApiError && err.status === 401) {
          window.location.href = "/auth/login";
          return;
        }
        setError(err instanceof ApiError ? err.message : "Could not verify the current user.");
      } finally {
        if (mounted) setLoading(false);
      }
    }

    void loadUser();
    return () => {
      mounted = false;
    };
  }, []);

  if (loading) {
    return (
      <main className="mx-auto max-w-5xl px-6 py-10">
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm">
          <p className="text-sm font-medium text-slate-600">Checking access...</p>
        </div>
      </main>
    );
  }

  if (error || !currentUser) {
    return (
      <AccessMessage
        eyebrow="Access check failed"
        title="This screen could not verify your session"
        message={error ?? "Please sign in again."}
      />
    );
  }

  const tenant = tenantFromUser(currentUser);
  const allowed = mode === "platform" ? currentUser.user.is_platform_staff : Boolean(tenant);

  if (!allowed) {
    return mode === "platform" ? (
      <AccessMessage
        eyebrow="Platform-only screen"
        title={title ?? "This screen is reserved for platform operations"}
        message="Institution users should use the website-builder dashboard. Platform onboarding, support, billing and security screens are hidden unless the signed-in user is platform staff."
      />
    ) : (
      <AccessMessage
        eyebrow="Institution context required"
        title={title ?? "This screen requires an institution tenant"}
        message="Sign in as an institution master admin, or select an institution context before opening website-builder tools."
      />
    );
  }

  if (mode === "tenant") {
    const routeRule = findRouteRule(pathname);
    if (routeRule) {
      const routeAccess = accessAllowed(currentUser, routeRule);
      if (!routeAccess.allowed) {
        return (
          <AccessMessage
            eyebrow="Assigned access required"
            title={title ?? `${routeRule.title} is not available for this login`}
            message={routeAccess.reason}
          />
        );
      }
    }
  }

  return <>{children}</>;
}

function AccessMessage({ eyebrow, title, message }: { eyebrow: string; title: string; message: string }) {
  return (
    <main className="mx-auto max-w-4xl px-6 py-10">
      <div className="rounded-3xl border border-amber-200 bg-amber-50 p-8 text-amber-950 shadow-sm">
        <p className="text-sm font-semibold uppercase tracking-wide text-amber-700">{eyebrow}</p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight">{title}</h1>
        <p className="mt-3 text-sm leading-6 text-amber-900">{message}</p>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-amber-900 ring-1 ring-amber-200 hover:bg-amber-100" href="/dashboard">
            Back to dashboard
          </Link>
          <Link className="rounded-xl border border-amber-300 px-4 py-2 text-sm font-semibold text-amber-900 hover:bg-amber-100" href="/auth/login">
            Sign in again
          </Link>
        </div>
      </div>
    </main>
  );
}
