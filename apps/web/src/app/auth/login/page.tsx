import { LoginForm } from "./login-form";

export const metadata = {
  title: "Login | HEI SaaS Platform",
};

export default function LoginPage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-7xl items-center justify-center px-6 py-12">
      <div className="grid w-full gap-8 lg:grid-cols-[1fr_440px] lg:items-center">
        <section className="max-w-2xl rounded-[2rem] border border-white/80 bg-white/70 p-8 shadow-sm backdrop-blur">
          <p className="mb-4 inline-flex rounded-full border border-blue-200 bg-blue-50 px-4 py-2 text-sm font-semibold uppercase tracking-wide text-blue-700">
            Institution website administration
          </p>
          <h1 className="text-4xl font-bold tracking-tight text-slate-950 md:text-5xl">
            Sign in to manage the public website.
          </h1>
          <p className="mt-5 text-base leading-8 text-slate-600">
            Access branding, pages, homepage sections, notices, documents, gallery, admissions information and disclosures from one controlled dashboard.
          </p>
          <div className="mt-6 grid gap-3 sm:grid-cols-3">
            <InfoTile title="Pages" body="Edit institutional content" />
            <InfoTile title="Media" body="Manage files and gallery" />
            <InfoTile title="Access" body="Use scoped staff roles" />
          </div>
        </section>
        <LoginForm />
      </div>
    </main>
  );
}

function InfoTile({ title, body }: { title: string; body: string }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white/80 p-4 shadow-sm">
      <h2 className="text-sm font-semibold text-slate-950">{title}</h2>
      <p className="mt-1 text-xs leading-5 text-slate-500">{body}</p>
    </div>
  );
}
