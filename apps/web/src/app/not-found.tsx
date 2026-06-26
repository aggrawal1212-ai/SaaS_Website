import Link from "next/link";

export default function NotFound() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12">
      <section className="max-w-xl rounded-[2rem] border border-slate-200 bg-white p-6 text-center sm:p-8 shadow-xl shadow-slate-950/5">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-lg font-black text-blue-700 ring-1 ring-blue-100" aria-hidden="true">
          404
        </div>
        <p className="mt-6 text-xs font-bold uppercase tracking-[0.28em] text-blue-700">Page not found</p>
        <h1 className="mt-3 text-3xl font-black tracking-tight text-slate-950">This public page is not available.</h1>
        <p className="mt-3 text-sm leading-7 text-slate-600">
          The link may be incorrect, unpublished, or no longer available on this public website.
        </p>
        <div className="mt-7 flex flex-wrap justify-center gap-3">
          <Link href="/" className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-800">
            Go to main site
          </Link>
          <Link href="/auth/login" className="inline-flex min-h-11 items-center rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700">
            Admin login
          </Link>
        </div>
      </section>
    </main>
  );
}
