import Link from "next/link";
import { PublicEmptyState, PublicSkipLink } from "../../../components/public-site/PublicAccessibility";
import {
  PublicInnerHero,
  publicInputClass,
  publicPrimaryButtonClass,
} from "../../../components/public-site/PublicPageShell";
import { PublicSiteHeader } from "../../../components/public-site/PublicSiteHeader";
import { fetchPublicSearch, fetchPublicSiteConfig, PUBLIC_SEARCH_REVALIDATE_SECONDS, type PublicSearchSourceType } from "../../../lib/public-site";
import { buildPublicListingMetadata, publicRobotsForConfig } from "../../../lib/public-metadata";

export const revalidate = 30;

const SEARCH_LIMIT = 10;
const PUBLIC_SEARCH_SOURCE_TYPES = new Set(["all", "public_page", "notice", "document", "disclosure_item"]);

function normalizeSourceType(value?: string): string {
  const normalized = (value ?? "all").trim() || "all";
  return PUBLIC_SEARCH_SOURCE_TYPES.has(normalized) ? normalized : "all";
}

interface PageProps {
  params: Promise<{ tenantSlug: string }>;
  searchParams: Promise<{ q?: string; source_type?: string; offset?: string }>;
}

function normalizeOffset(value?: string): number {
  const parsed = Number.parseInt(value ?? "0", 10);
  if (Number.isNaN(parsed) || parsed < 0) return 0;
  return parsed;
}

function searchHref(tenantSlug: string, query: string, sourceType: string, offset = 0) {
  const params = new URLSearchParams();
  if (query) params.set("q", query);
  if (sourceType && sourceType !== "all") params.set("source_type", sourceType);
  if (offset > 0) params.set("offset", String(offset));
  const queryString = params.toString();
  return `/${tenantSlug}/search${queryString ? `?${queryString}` : ""}`;
}

function resultRange(count: number, offset: number, pageSize: number) {
  if (count === 0) return "0";
  const start = offset + 1;
  const end = Math.min(offset + pageSize, count);
  return `${start}-${end}`;
}

export async function generateMetadata({ params, searchParams }: PageProps) {
  const { tenantSlug } = await params;
  const { q = "" } = await searchParams;
  const trimmedQuery = q.trim();
  try {
    const siteConfig = await fetchPublicSiteConfig(tenantSlug);
    return buildPublicListingMetadata(
      tenantSlug,
      trimmedQuery ? `search?q=${encodeURIComponent(trimmedQuery)}` : "search",
      trimmedQuery ? `Search: ${trimmedQuery}` : "Public search",
      "Search public pages, notices, documents, and UGC disclosure content.",
      siteConfig.public_urls?.canonical_base_url,
      publicRobotsForConfig(siteConfig),
    );
  } catch {
    return buildPublicListingMetadata(
      tenantSlug,
      trimmedQuery ? `search?q=${encodeURIComponent(trimmedQuery)}` : "search",
      trimmedQuery ? `Search: ${trimmedQuery}` : "Public search",
      "Search public pages, notices, documents, and UGC disclosure content.",
    );
  }
}

export default async function PublicSearchPage({ params, searchParams }: PageProps) {
  const { tenantSlug } = await params;
  const { q = "", source_type: rawSourceType = "all", offset: rawOffset } = await searchParams;
  const trimmedQuery = q.trim();
  const selectedSourceType = normalizeSourceType(rawSourceType);
  const offset = normalizeOffset(rawOffset);
  const [siteConfig, payload] = await Promise.all([
    fetchPublicSiteConfig(tenantSlug),
    trimmedQuery
      ? fetchPublicSearch(tenantSlug, trimmedQuery, {
          sourceType: selectedSourceType,
          limit: SEARCH_LIMIT,
          offset,
        })
      : Promise.resolve(null),
  ]);
  const results = payload?.results ?? [];
  const sourceTypes: PublicSearchSourceType[] = payload?.source_types ?? [
    { key: "all", label: "All", count: 0 },
    { key: "public_page", label: "Public page", count: 0 },
    { key: "notice", label: "Notice", count: 0 },
    { key: "document", label: "Document", count: 0 },
    { key: "disclosure_item", label: "UGC disclosure", count: 0 },
  ];
  const pagination = payload?.pagination;
  const activeSourceType = payload?.source_type ?? selectedSourceType;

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
        eyebrow="Public search"
        title="Search the institution website"
        description="Search published public pages, notices, documents, and UGC disclosure content. Private or restricted files are not included."
        maxWidthClass="max-w-5xl"
      >
        <form method="get" className="grid gap-3 sm:grid-cols-[1fr_auto]">
          <label className="sr-only" htmlFor="public-search-query">Search keyword</label>
          <input
            id="public-search-query"
            type="text"
            name="q"
            defaultValue={trimmedQuery}
            placeholder="Search notices, disclosures, documents..."
            className={`${publicInputClass} min-h-11 w-full`}
          />
          <input type="hidden" name="source_type" value={activeSourceType} aria-label="Search source type" />
          <button type="submit" className={`${publicPrimaryButtonClass} px-5`}>
            Search
          </button>
        </form>
      </PublicInnerHero>

      <section className="mx-auto max-w-5xl px-4 sm:px-6 py-8">
        {!trimmedQuery && (
          <PublicEmptyState
            title="Search the public website"
            description="Enter a keyword to search public pages, notices, documents, and UGC disclosures. Private or restricted files are not included."
          />
        )}

        {trimmedQuery && (
          <div className="mb-5 rounded-3xl border border-slate-200 bg-white p-4 shadow-sm">
            <p className="text-sm font-semibold text-slate-700">Filter results</p>
            <div className="mt-3 flex flex-wrap gap-2">
              {sourceTypes.map((sourceType) => {
                const isActive = sourceType.key === activeSourceType;
                return (
                  <Link
                    key={sourceType.key}
                    href={searchHref(tenantSlug, trimmedQuery, sourceType.key)}
                    className={`inline-flex min-h-10 items-center rounded-full border px-3 py-1 text-sm font-semibold ${
                      isActive
                        ? "border-blue-700 bg-blue-700 text-white"
                        : "border-slate-200 bg-slate-50 text-slate-700 hover:border-blue-300 hover:bg-blue-50"
                    }`}
                  >
                    {sourceType.label} <span className="opacity-80">{sourceType.count}</span>
                  </Link>
                );
              })}
            </div>
          </div>
        )}

        {trimmedQuery && !results.length && (
          <PublicEmptyState
            title="No public results found"
            description={`No public results were found for “${trimmedQuery}”${activeSourceType !== "all" ? " in the selected filter" : ""}.`}
          />
        )}

        {!!results.length && pagination && (
          <div>
            <div className="mb-4 flex flex-col gap-2 text-sm text-slate-600 md:flex-row md:items-center md:justify-between">
              <p>
                Showing {resultRange(pagination.count, pagination.offset, pagination.limit)} of {pagination.count} result(s) for “{trimmedQuery}”.
              </p>
              {activeSourceType !== "all" && (
                <Link href={searchHref(tenantSlug, trimmedQuery, "all")} className="inline-flex min-h-10 items-center font-semibold text-blue-700 underline-offset-4 hover:underline">
                  Clear filter
                </Link>
              )}
            </div>
            <ul className="space-y-4">
              {results.map((result, index) => (
                <li key={`${result.public_url}-${index}`} className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                    <Link href={result.public_url || `/${tenantSlug}`} className="overflow-wrap-anywhere text-lg font-semibold text-blue-700 underline-offset-4 hover:underline">
                      {result.title}
                    </Link>
                    <span className="w-max rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-600">
                      {result.source_label || result.source_type}
                    </span>
                  </div>
                  {result.snippet && <p className="mt-2 line-clamp-3 text-sm leading-6 text-slate-600">{result.snippet}</p>}
                </li>
              ))}
            </ul>
            {(pagination.previous_offset !== null || pagination.next_offset !== null) && (
              <nav className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between" aria-label="Search results pagination">
                {pagination.previous_offset !== null ? (
                  <Link
                    href={searchHref(tenantSlug, trimmedQuery, activeSourceType, pagination.previous_offset)}
                    className="inline-flex min-h-11 items-center rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-300 hover:bg-blue-50"
                  >
                    Previous
                  </Link>
                ) : (
                  <span />
                )}
                {pagination.next_offset !== null && (
                  <Link
                    href={searchHref(tenantSlug, trimmedQuery, activeSourceType, pagination.next_offset)}
                    className="inline-flex min-h-11 items-center rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-300 hover:bg-blue-50"
                  >
                    Next
                  </Link>
                )}
              </nav>
            )}
          </div>
        )}
      </section>
    </main>
    </>
  );
}

