import Link from "next/link";
import { Suspense } from "react";
import { ResetPasswordForm } from "./reset-password-form";

export const metadata = {
  title: "Set new password | HEI SaaS Platform",
};

export default function ResetPasswordPage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-xl items-center justify-center px-6 py-12">
      <section className="w-full rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Account recovery</p>
        <h1 className="mt-3 text-3xl font-bold tracking-tight text-slate-950">Set a new password</h1>
        <p className="mt-3 text-sm leading-6 text-slate-600">
          Use the secure link from your reset email. After changing the password, return to the login screen.
        </p>
        <Suspense fallback={<p className="mt-6 text-sm text-slate-600">Loading reset form...</p>}>
          <ResetPasswordForm />
        </Suspense>
        <Link className="mt-6 inline-block text-sm font-medium text-blue-700 hover:text-blue-900" href="/auth/login">
          Return to login
        </Link>
      </section>
    </main>
  );
}
