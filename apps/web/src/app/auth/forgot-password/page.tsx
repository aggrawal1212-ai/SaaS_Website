import Link from "next/link";
import { ForgotPasswordForm } from "./forgot-password-form";

export const metadata = {
  title: "Reset password | HEI SaaS Platform",
};

export default function ForgotPasswordPage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-xl items-center justify-center px-6 py-12">
      <section className="w-full rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Account recovery</p>
        <h1 className="mt-3 text-3xl font-bold tracking-tight text-slate-950">Reset your password</h1>
        <p className="mt-3 text-sm leading-6 text-slate-600">
          Enter your admin email address. If the account exists, the platform will send a secure reset link.
        </p>
        <ForgotPasswordForm />
        <Link className="mt-6 inline-block text-sm font-medium text-blue-700 hover:text-blue-900" href="/auth/login">
          Return to login
        </Link>
      </section>
    </main>
  );
}
