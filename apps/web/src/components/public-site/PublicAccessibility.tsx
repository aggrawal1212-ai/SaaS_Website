import type { ReactNode } from "react";

export function PublicSkipLink() {
  return (
    <a
      href="#main-content"
      className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[80] focus:rounded-xl focus:bg-slate-950 focus:px-4 focus:py-3 focus:text-sm focus:font-semibold focus:text-white focus:shadow-xl"
    >
      Skip to main content
    </a>
  );
}

export function PublicEmptyState({
  title,
  description,
  children,
  align = "left",
}: {
  title: string;
  description: string;
  children?: ReactNode;
  align?: "left" | "center";
}) {
  const centered = align === "center";
  return (
    <div
      className={`rounded-[1.75rem] border border-dashed border-slate-300 bg-white p-5 text-slate-700 shadow-sm shadow-slate-950/5 sm:p-7 ${
        centered ? "text-center" : ""
      }`}
      role="status"
      aria-live="polite"
    >
      <div
        className={`mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-50 text-xl font-black text-blue-700 ring-1 ring-blue-100 ${
          centered ? "mx-auto" : ""
        }`}
        aria-hidden="true"
      >
        i
      </div>
      <h2 className="text-xl font-bold text-slate-950">{title}</h2>
      <p className={`mt-2 text-sm leading-7 text-slate-600 ${centered ? "mx-auto max-w-2xl" : "max-w-3xl"}`}>
        {description}
      </p>
      {children ? <div className={`mt-5 flex flex-wrap gap-3 ${centered ? "justify-center" : ""}`}>{children}</div> : null}
    </div>
  );
}

export function PublicPageBackLink({ href, children = "← Public home" }: { href: string; children?: ReactNode }) {
  return (
    <a href={href} className="inline-flex min-h-10 items-center text-sm font-medium text-blue-700 underline-offset-4 hover:underline focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2">
      {children}
    </a>
  );
}
