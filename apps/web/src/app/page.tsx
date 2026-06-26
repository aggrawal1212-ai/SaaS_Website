import Link from "next/link";

export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen max-w-7xl flex-col justify-center px-6 py-16">
      <section className="grid gap-8 lg:grid-cols-[1.05fr_0.95fr] lg:items-center">
        <div>
          <p className="mb-4 inline-flex rounded-full border border-blue-200 bg-white/80 px-4 py-2 text-sm font-semibold uppercase tracking-wide text-blue-700 shadow-sm">
            HEI Website Builder
          </p>
          <h1 className="max-w-4xl text-4xl font-bold tracking-tight text-slate-950 md:text-6xl">
            Public websites for Indian higher education institutions.
          </h1>
          <p className="mt-6 max-w-3xl text-lg leading-8 text-slate-600">
            Create institution-specific websites with controlled admin access, editable sample content, pages, notices, documents, gallery, admissions information and mandatory disclosures.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link className="rounded-2xl bg-blue-700 px-5 py-3 text-sm font-semibold text-white shadow-sm hover:-translate-y-0.5 hover:bg-blue-800 hover:shadow-md" href="/auth/login">
              Open admin login
            </Link>
            <Link className="rounded-2xl border border-slate-300 bg-white/80 px-5 py-3 text-sm font-semibold text-slate-700 shadow-sm hover:-translate-y-0.5 hover:border-blue-400 hover:text-blue-700 hover:shadow-md" href="/activation-request">
              Request activation
            </Link>
          </div>
        </div>

        <div className="rounded-[2rem] border border-white/80 bg-white/85 p-5 shadow-xl shadow-slate-200/70 backdrop-blur">
          <div className="overflow-hidden rounded-[1.5rem] border border-slate-200 bg-slate-950 text-white shadow-sm">
            <div className="bg-gradient-to-r from-blue-700 via-indigo-700 to-fuchsia-600 p-6">
              <p className="text-sm font-semibold uppercase tracking-wide text-blue-100">Platform model</p>
              <h2 className="mt-2 text-2xl font-bold">One builder, scoped institution control</h2>
            </div>
            <div className="grid gap-3 p-5">
              <ProductStep label="01" title="Create institution" body="Select institution category, subtype, allowed website areas and master-admin access code." />
              <ProductStep label="02" title="Build website" body="Use a complete editable sample website or start from a blank structure." />
              <ProductStep label="03" title="Delegate safely" body="Create sub-admins restricted to assigned pages, documents, gallery and disclosures." />
            </div>
          </div>
        </div>
      </section>

      <section className="mt-10 grid gap-4 md:grid-cols-3">
        <FeatureCard title="Institution-specific" body="Each institution receives its own dashboard, public slug, access policy and feature set." />
        <FeatureCard title="Website-first scope" body="Admissions, notices, documents and disclosures are handled as public website information." />
        <FeatureCard title="Clean administration" body="Admins work from focused editors for branding, pages, homepage sections, menus and media." />
      </section>
    </main>
  );
}

function FeatureCard({ title, body }: { title: string; body: string }) {
  return (
    <div className="rounded-3xl border border-white/80 bg-white/85 p-6 shadow-sm backdrop-blur hover:-translate-y-0.5 hover:shadow-md">
      <h2 className="font-semibold text-slate-950">{title}</h2>
      <p className="mt-2 text-sm leading-6 text-slate-600">{body}</p>
    </div>
  );
}

function ProductStep({ label, title, body }: { label: string; title: string; body: string }) {
  return (
    <div className="rounded-2xl border border-white/10 bg-white/10 p-4">
      <p className="text-xs font-bold tracking-wide text-blue-200">{label}</p>
      <h3 className="mt-1 font-semibold text-white">{title}</h3>
      <p className="mt-1 text-sm leading-6 text-slate-300">{body}</p>
    </div>
  );
}
