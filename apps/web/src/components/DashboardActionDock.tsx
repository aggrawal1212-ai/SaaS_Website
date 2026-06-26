"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { logout } from "../lib/auth";

export function DashboardActionDock() {
  const router = useRouter();
  const [loggingOut, setLoggingOut] = useState(false);

  async function handleLogout() {
    if (loggingOut) return;
    setLoggingOut(true);
    try {
      await logout();
    } finally {
      router.replace("/auth/login");
    }
  }

  return (
    <div className="fixed bottom-5 right-5 z-50 flex max-w-[calc(100vw-2.5rem)] flex-wrap justify-end gap-2">
      <Link
        href="/dashboard"
        className="rounded-full bg-slate-950 px-4 py-2 text-sm font-semibold text-white shadow-lg shadow-slate-300/70 ring-1 ring-white/30 hover:bg-slate-800"
      >
        Dashboard
      </Link>
      <Link
        href="/dashboard/website"
        className="rounded-full bg-blue-700 px-4 py-2 text-sm font-semibold text-white shadow-lg shadow-blue-200/70 ring-1 ring-white/30 hover:bg-blue-800"
      >
        Continue website
      </Link>
      <button
        type="button"
        disabled={loggingOut}
        onClick={handleLogout}
        className="rounded-full border border-red-200 bg-white px-4 py-2 text-sm font-semibold text-red-700 shadow-lg shadow-red-100/70 ring-1 ring-white/30 hover:border-red-300 hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {loggingOut ? "Logging out..." : "Logout"}
      </button>
    </div>
  );
}
