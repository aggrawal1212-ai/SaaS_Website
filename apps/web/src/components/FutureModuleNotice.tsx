import Link from "next/link";

interface FutureModuleNoticeProps {
  moduleName: string;
  description: string;
  websiteAlternative?: string;
}

export function FutureModuleNotice({ moduleName, description, websiteAlternative }: FutureModuleNoticeProps) {
  return (
    <main className="mx-auto max-w-5xl px-6 py-10">
      <div className="rounded-3xl border border-amber-200 bg-amber-50 p-8 text-amber-950 shadow-sm">
        <p className="text-sm font-semibold uppercase tracking-wide text-amber-700">Future module / not enabled</p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight">{moduleName}</h1>
        <p className="mt-3 text-sm leading-6 text-amber-900">{description}</p>
        {websiteAlternative ? <p className="mt-3 text-sm leading-6 text-amber-900">{websiteAlternative}</p> : null}
        <div className="mt-6 flex flex-wrap gap-3">
          <Link className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-amber-900 ring-1 ring-amber-200 hover:bg-amber-100" href="/dashboard">
            Back to website-builder dashboard
          </Link>
          <Link className="rounded-xl border border-amber-300 px-4 py-2 text-sm font-semibold text-amber-900 hover:bg-amber-100" href="/dashboard/website/pages">
            Manage public pages
          </Link>
          <Link className="rounded-xl border border-amber-300 px-4 py-2 text-sm font-semibold text-amber-900 hover:bg-amber-100" href="/dashboard/public-content">
            Notices and contact info
          </Link>
          <Link className="rounded-xl border border-amber-300 px-4 py-2 text-sm font-semibold text-amber-900 hover:bg-amber-100" href="/dashboard/media">
            Media Library
          </Link>
        </div>
      </div>
    </main>
  );
}
