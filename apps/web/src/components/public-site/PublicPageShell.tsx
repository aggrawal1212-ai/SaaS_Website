import Link from "next/link";
import type { ReactNode } from "react";
import type { PublicSiteConfig } from "../../lib/public-site";

type Theme = PublicSiteConfig["theme"];

export interface PublicHeroStat {
  label: string;
  value: string | number;
  tone?: "neutral" | "success" | "warning" | "critical";
}

function tint(color: string, alpha = "16"): string {
  return color.startsWith("#") ? `${color}${alpha}` : "rgba(255, 255, 255, 0.16)";
}

function statClass(tone: PublicHeroStat["tone"] = "neutral") {
  if (tone === "critical") return "border-red-100 bg-red-50 text-red-800";
  if (tone === "warning") return "border-amber-100 bg-amber-50 text-amber-800";
  if (tone === "success") return "border-emerald-100 bg-emerald-50 text-emerald-800";
  return "border-white/20 bg-white/10 text-white";
}

export function PublicInnerHero({
  tenantSlug,
  theme,
  eyebrow,
  title,
  description,
  backHref,
  backLabel = "Public home",
  children,
  stats = [],
  maxWidthClass = "max-w-7xl",
}: {
  tenantSlug: string;
  theme: Theme;
  eyebrow: string;
  title: string;
  description: ReactNode;
  backHref?: string;
  backLabel?: string;
  children?: ReactNode;
  stats?: PublicHeroStat[];
  maxWidthClass?: string;
}) {
  const resolvedBackHref = backHref ?? `/${tenantSlug}`;
  return (
    <section
      className="border-b border-slate-200 px-4 py-7 text-white sm:px-6 md:py-10"
      style={{
        background: `radial-gradient(circle at top right, ${tint(theme.accent_color, "42")}, transparent 34%), linear-gradient(135deg, ${theme.secondary_color}, ${theme.primary_color})`,
      }}
    >
      <div className={`mx-auto ${maxWidthClass}`}>
        <Link
          href={resolvedBackHref}
          className="inline-flex min-h-10 items-center rounded-full bg-white/10 px-4 py-2 text-sm font-semibold text-white ring-1 ring-white/20 transition hover:bg-white/20 focus-visible:ring-2 focus-visible:ring-white/70"
        >
          ← {backLabel}
        </Link>
        <div className="mt-6 grid min-w-0 gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(280px,440px)] lg:items-end">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.28em]" style={{ color: theme.accent_color }}>
              {eyebrow}
            </p>
            <h1 className="mt-3 text-3xl font-black tracking-tight sm:text-4xl md:text-5xl">
              {title}
            </h1>
            <div className="mt-4 max-w-3xl text-sm leading-7 text-slate-100 md:text-base">
              {description}
            </div>
          </div>
          {children ? (
            <div className="min-w-0 rounded-[1.75rem] border border-white/20 bg-white p-4 text-slate-900 shadow-2xl shadow-slate-950/20">
              {children}
            </div>
          ) : null}
        </div>
        {stats.length ? (
          <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {stats.map((stat) => (
              <div key={`${stat.label}-${stat.value}`} className={`rounded-2xl border p-4 shadow-sm ${statClass(stat.tone)}`}>
                <p className="text-xs font-bold uppercase tracking-wide opacity-75">{stat.label}</p>
                <p className="mt-1 text-2xl font-black">{stat.value}</p>
              </div>
            ))}
          </div>
        ) : null}
      </div>
    </section>
  );
}

export function PublicSectionCard({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={`rounded-[1.75rem] border border-slate-200 bg-white shadow-sm shadow-slate-950/5 ${className}`}>
      {children}
    </div>
  );
}

export function PublicResultHeading({
  title,
  description,
  countLabel,
  children,
}: {
  title: string;
  description?: ReactNode;
  countLabel?: string;
  children?: ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
      <div>
        <h2 className="text-xl font-bold text-slate-950">{title}</h2>
        {description ? <div className="mt-1 text-sm leading-6 text-slate-600">{description}</div> : null}
      </div>
      <div className="flex flex-wrap gap-2 sm:justify-end">
        {countLabel ? (
          <span className="w-max rounded-2xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm font-semibold text-blue-800">
            {countLabel}
          </span>
        ) : null}
        {children}
      </div>
    </div>
  );
}


export function PublicMetaGrid({
  items,
}: {
  items: Array<{ label: string; value?: string | number | null }>;
}) {
  const visibleItems = items.filter((item) => item.value !== null && item.value !== undefined && String(item.value).trim() !== "");
  if (!visibleItems.length) return null;
  return (
    <dl className="grid min-w-0 gap-3 sm:grid-cols-2">
      {visibleItems.map((item) => (
        <div key={item.label} className="rounded-2xl bg-slate-50 p-4 ring-1 ring-slate-200">
          <dt className="text-xs font-bold uppercase tracking-wide text-slate-500">{item.label}</dt>
          <dd className="mt-1 text-sm font-semibold text-slate-900">{item.value}</dd>
        </div>
      ))}
    </dl>
  );
}

export const publicInputClass =
  "min-h-11 min-w-0 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-100";

export const publicPrimaryButtonClass =
  "inline-flex min-h-11 items-center justify-center rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-800 focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2";

export const publicSecondaryButtonClass =
  "inline-flex min-h-11 items-center justify-center rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700 focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2";
