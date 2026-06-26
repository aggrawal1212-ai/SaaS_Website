import Link from "next/link";
import { PublicEmptyState, PublicSkipLink } from "../../../components/public-site/PublicAccessibility";
import { PublicDisclosureItemCard } from "../../../components/public-site/PublicDisclosureItemCard";
import {
  PublicInnerHero,
  PublicResultHeading,
  publicInputClass,
  publicPrimaryButtonClass,
} from "../../../components/public-site/PublicPageShell";
import { PublicSiteHeader } from "../../../components/public-site/PublicSiteHeader";
import {
  fetchPublicDisclosures,
  fetchPublicSiteConfig,
  groupDisclosuresBySection,
  PUBLIC_PAGE_REVALIDATE_SECONDS,
  type PublicDisclosure,
} from "../../../lib/public-site";
import { buildPublicListingMetadata, publicRobotsForConfig } from "../../../lib/public-metadata";

export const revalidate = 120;

interface PageProps {
  params: Promise<{ tenantSlug: string }>;
  searchParams: Promise<{ q?: string; section?: string; freshness?: string }>;
}

const freshnessOptions = [
  { value: "", label: "All review statuses" },
  { value: "fresh", label: "Fresh" },
  { value: "due_soon", label: "Review due soon" },
  { value: "overdue", label: "Review overdue" },
  { value: "not_applicable", label: "Not applicable" },
  { value: "unknown", label: "Review date unavailable" },
];

function normalize(value: string | undefined | null): string {
  return (value ?? "").trim().toLowerCase();
}

function matchesDisclosureQuery(item: PublicDisclosure, query: string): boolean {
  if (!query) return true;
  return [
    item.code,
    item.public_code,
    item.title,
    item.section,
    item.section_name,
    item.content_body,
    item.not_applicable_reason,
  ]
    .join(" ")
    .toLowerCase()
    .includes(query);
}

function buildDisclosureQuery(params: { q?: string; section?: string; freshness?: string }) {
  const query = new URLSearchParams();
  if (params.q) query.set("q", params.q);
  if (params.section) query.set("section", params.section);
  if (params.freshness) query.set("freshness", params.freshness);
  const value = query.toString();
  return value ? `?${value}` : "";
}

export async function generateMetadata({ params }: PageProps) {
  const { tenantSlug } = await params;
  try {
    const siteConfig = await fetchPublicSiteConfig(tenantSlug);
    return buildPublicListingMetadata(
      tenantSlug,
      "disclosures",
      "UGC disclosures",
      "Published UGC public self-disclosure information.",
      siteConfig.public_urls?.canonical_base_url,
      publicRobotsForConfig(siteConfig),
    );
  } catch {
    return buildPublicListingMetadata(tenantSlug, "disclosures", "UGC disclosures", "Published UGC public self-disclosure information.");
  }
}

export default async function PublicDisclosuresPage({ params, searchParams }: PageProps) {
  const { tenantSlug } = await params;
  const { q, section, freshness } = await searchParams;
  const [siteConfig, payload] = await Promise.all([
    fetchPublicSiteConfig(tenantSlug),
    fetchPublicDisclosures(tenantSlug),
  ]);
  const query = normalize(q);
  const filteredResults = payload.results.filter((item) => {
    const matchesQuery = matchesDisclosureQuery(item, query);
    const matchesSection = !section || item.section === section;
    const matchesFreshness = !freshness || item.freshness.status === freshness;
    return matchesQuery && matchesSection && matchesFreshness;
  });
  const grouped = groupDisclosuresBySection(filteredResults);
  const activeSection = payload.sections.find((row) => row.code === section);

  return (
    <>
      <PublicSkipLink />
      <main id="main-content" tabIndex={-1} className="min-h-screen bg-slate-50" style={{ fontFamily: siteConfig.theme.font_family }}>
        <PublicSiteHeader
          tenantSlug={tenantSlug}
          institutionName={siteConfig.tenant.name}
          siteTitle={siteConfig.website.site_title}
          theme={siteConfig.theme}
          navigation={siteConfig.navigation}
          searchEnabled={siteConfig.settings.search_enabled}
        />
        <PublicInnerHero
          tenantSlug={tenantSlug}
          theme={siteConfig.theme}
          eyebrow="Mandatory public information"
          title="UGC Public Self-Disclosure"
          description={`${payload.tenant.name}. This page shows formally published disclosure content and items marked Not Applicable by the institution.`}
          stats={[
            { label: "Public items", value: payload.summary.total_public_items },
            { label: "Published", value: payload.summary.published_items, tone: "success" },
            { label: "Not applicable", value: payload.summary.not_applicable_items },
            { label: "Review due soon", value: payload.summary.review_due_soon_items ?? 0, tone: "warning" },
            { label: "Review overdue", value: payload.summary.review_overdue_items ?? 0, tone: "critical" },
          ]}
        >
          <form action={`/${tenantSlug}/disclosures`}>
            <label className="text-xs font-bold uppercase tracking-wide text-slate-500" htmlFor="disclosure-search">Find disclosure information</label>
            <div className="mt-2 grid gap-2 sm:grid-cols-[1fr_auto]">
              <input id="disclosure-search" name="q" defaultValue={q ?? ""} placeholder="Search by code, section or title" className={publicInputClass} />
              <button className={publicPrimaryButtonClass} type="submit">Search</button>
            </div>
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              <select name="section" aria-label="Filter by disclosure section" defaultValue={section ?? ""} className={publicInputClass}>
                <option value="">All sections</option>
                {payload.sections.map((row) => <option key={row.code} value={row.code}>{row.name}</option>)}
              </select>
              <select name="freshness" aria-label="Filter by review status" defaultValue={freshness ?? ""} className={publicInputClass}>
                {freshnessOptions.map((row) => <option key={row.value || "all"} value={row.value}>{row.label}</option>)}
              </select>
            </div>
          </form>
        </PublicInnerHero>

        <div className="mx-auto grid max-w-7xl gap-8 px-4 py-8 lg:grid-cols-[300px_1fr]">
          <aside aria-label="Disclosure sections" className="h-max rounded-3xl border border-slate-200 bg-white p-5 shadow-sm lg:sticky lg:top-36">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">Sections</h2>
            <nav className="mt-4 space-y-2" aria-label="Disclosure section links">
              <Link href={`/${tenantSlug}/disclosures${buildDisclosureQuery({ q, freshness })}`} className={`block rounded-xl px-3 py-2 text-sm font-semibold ${!section ? "bg-blue-600 text-white" : "text-slate-700 hover:bg-blue-50 hover:text-blue-700"}`}>
                All sections
              </Link>
              {payload.sections.map((row) => (
                <Link key={row.code} href={`/${tenantSlug}/disclosures${buildDisclosureQuery({ q, section: row.code, freshness })}`} className={`block rounded-xl px-3 py-2 text-sm ${section === row.code ? "bg-blue-600 font-semibold text-white" : "text-slate-700 hover:bg-blue-50 hover:text-blue-700"}`}>
                  {row.name}
                  <span className="ml-2 text-xs opacity-70">{row.items_count}</span>
                </Link>
              ))}
            </nav>
            <div className="mt-5 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
              <p className="font-semibold">Review indicators</p>
              <p className="mt-1 leading-6">“Due soon” and “overdue” mean the published record should be reviewed by the institution. They do not hide the public item.</p>
            </div>
            <Link href={`/${tenantSlug}/contact`} className="mt-5 inline-block rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white">
              Contact institution
            </Link>
          </aside>

          <section className="space-y-8">
            <PublicResultHeading
              title={activeSection?.name ?? "All public disclosure items"}
              countLabel={`${filteredResults.length} matching item${filteredResults.length === 1 ? "" : "s"}`}
            >
              {(q || section || freshness) ? (
                <Link className="w-max inline-flex min-h-11 items-center rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700" href={`/${tenantSlug}/disclosures`}>
                  Clear filters
                </Link>
              ) : null}
            </PublicResultHeading>

            {!grouped.length && (
              <PublicEmptyState
                title="No public disclosure items available"
                description="No published or not-applicable disclosure items match the selected search and filters."
              />
            )}

            {grouped.map((group) => (
              <section key={group.sectionCode} id={group.sectionCode} className="scroll-mt-40">
                <div className="mb-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-blue-700">{group.sectionCode}</p>
                  <h2 className="mt-1 text-2xl font-bold text-slate-950">{group.sectionName}</h2>
                </div>
                <div className="space-y-4">
                  {group.items.map((item) => <PublicDisclosureItemCard key={item.code} item={item} />)}
                </div>
              </section>
            ))}
          </section>
        </div>
      </main>
    </>
  );
}


