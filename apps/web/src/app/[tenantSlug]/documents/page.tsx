import Link from "next/link";
import { PublicEmptyState, PublicSkipLink } from "../../../components/public-site/PublicAccessibility";
import {
  PublicInnerHero,
  PublicResultHeading,
  publicInputClass,
  publicPrimaryButtonClass,
} from "../../../components/public-site/PublicPageShell";
import { PublicSiteHeader } from "../../../components/public-site/PublicSiteHeader";
import { fetchPublicDocuments, fetchPublicSiteConfig, PUBLIC_PAGE_REVALIDATE_SECONDS, publicAssetUrl } from "../../../lib/public-site";
import { buildPublicListingMetadata, publicRobotsForConfig } from "../../../lib/public-metadata";

export const revalidate = 120;

interface PageProps {
  params: Promise<{ tenantSlug: string }>;
  searchParams: Promise<{ category?: string; q?: string }>;
}

function formatBytes(value: number): string {
  if (!Number.isFinite(value) || value <= 0) return "Size not available";
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / (1024 * 1024)).toFixed(1)} MB`;
}

function metadataTitle(metadata: Record<string, unknown>, fallback: string): string {
  const value = metadata.title ?? metadata.public_label;
  return typeof value === "string" && value.trim() ? value : fallback;
}

function formatDateOnly(value?: string | null): string {
  if (!value) return "not set";
  return new Intl.DateTimeFormat("en-IN", { dateStyle: "medium" }).format(new Date(value));
}

export async function generateMetadata({ params }: PageProps) {
  const { tenantSlug } = await params;
  try {
    const siteConfig = await fetchPublicSiteConfig(tenantSlug);
    return buildPublicListingMetadata(
      tenantSlug,
      "documents",
      "Documents",
      "Public document library, forms, academic calendars, statutory documents, and downloads.",
      siteConfig.public_urls?.canonical_base_url,
      publicRobotsForConfig(siteConfig),
    );
  } catch {
    return buildPublicListingMetadata(tenantSlug, "documents", "Documents", "Public document library, forms, academic calendars, statutory documents, and downloads.");
  }
}

export default async function PublicDocumentsPage({ params, searchParams }: PageProps) {
  const { tenantSlug } = await params;
  const { category, q } = await searchParams;
  const [siteConfig, payload] = await Promise.all([
    fetchPublicSiteConfig(tenantSlug),
    fetchPublicDocuments(tenantSlug, category, q),
  ]);
  const activeCategory = payload.categories.find((item) => item.key === category);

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
          eyebrow="Public downloads"
          title="Document library"
          description="Academic calendars, forms, statutory documents, syllabus files, brochures, and public downloads grouped by institutional categories."
          stats={[
            { label: "Documents", value: payload.results.length },
            { label: "Categories", value: payload.categories.length },
          ]}
        >
          <form action={`/${tenantSlug}/documents`}>
            {category ? <input type="hidden" name="category" value={category} aria-label="Document category" /> : null}
            <label className="text-xs font-bold uppercase tracking-wide text-slate-500" htmlFor="document-search">Find a document</label>
            <div className="mt-2 grid gap-2 sm:grid-cols-[1fr_auto]">
              <input id="document-search" name="q" defaultValue={q ?? ""} placeholder="Search by title, filename or category" className={`${publicInputClass} w-full`} />
              <button className={publicPrimaryButtonClass} type="submit">Search</button>
            </div>
          </form>
        </PublicInnerHero>

        <section className="mx-auto grid max-w-7xl gap-6 px-4 sm:px-6 py-8 lg:grid-cols-[280px_1fr]">
          <aside aria-label="Document categories" className="h-max rounded-3xl border border-slate-200 bg-white p-4 shadow-sm lg:sticky lg:top-36">
            <h2 className="px-2 text-sm font-bold text-slate-950">Categories</h2>
            <div className="mt-4 space-y-2">
              <Link href={`/${tenantSlug}/documents${q ? `?q=${encodeURIComponent(q)}` : ""}`} className={`block rounded-2xl px-3 py-2 text-sm font-semibold ${!category ? "bg-blue-600 text-white" : "text-slate-700 hover:bg-slate-100"}`}>
                All documents
              </Link>
              {payload.categories.map((item) => {
                const href = `/${tenantSlug}/documents?category=${encodeURIComponent(item.key)}${q ? `&q=${encodeURIComponent(q)}` : ""}`;
                return (
                  <Link key={item.key} href={href} className={`block rounded-2xl px-3 py-2 text-sm font-semibold ${category === item.key ? "bg-blue-600 text-white" : "text-slate-700 hover:bg-slate-100"}`}>
                    <span>{item.name}</span>
                    <span className="ml-2 text-xs opacity-70">{item.asset_count}</span>
                  </Link>
                );
              })}
            </div>
          </aside>

          <section>
            <PublicResultHeading
              title={activeCategory ? activeCategory.name : "All public documents"}
              description={activeCategory?.description || "Only public, current files are shown here."}
              countLabel={`${payload.results.length} result${payload.results.length === 1 ? "" : "s"}`}
            />

            {!payload.results.length ? (
              <PublicEmptyState
                title="No public documents available"
                description={activeCategory ? "No public documents are currently published in this selected category or search." : "The institution has not published public downloads yet."}
              />
            ) : (
              <div className="grid gap-4">
                {payload.results.map((document) => (
                  <article key={document.id} id={`document-${document.id}`} className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md">
                    <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">{document.category_name || "Uncategorised"}</p>
                        <h3 className="mt-1 overflow-wrap-anywhere text-xl font-bold text-slate-950">{document.title || metadataTitle(document.metadata, document.original_filename)}</h3>
                        <p className="mt-2 overflow-wrap-anywhere text-sm text-slate-500">{document.file_type.toUpperCase()} · {document.original_filename} · {formatBytes(document.size_bytes)}</p>
                        {document.governance?.review_status && document.governance.review_status !== "active" ? (
                          <p className="mt-2 text-xs font-semibold text-amber-700">Lifecycle: {document.governance.review_status.replaceAll("_", " ")} · Review due {formatDateOnly(document.governance.review_due_at)} · Expires {formatDateOnly(document.governance.expires_at)}</p>
                        ) : null}
                        {document.governance?.alt_text_required && !document.governance.has_required_alt_text ? (
                          <p className="mt-2 text-xs font-semibold text-amber-700">Image accessibility metadata is pending review.</p>
                        ) : null}
                        {typeof document.public_download_count === "number" ? (
                          <p className="mt-2 text-xs text-slate-500">Downloads recorded: {document.public_download_count}</p>
                        ) : null}
                      </div>
                      {(document.public_download_url || document.url) ? (
                        <a href={publicAssetUrl(document.public_download_url || document.url || "")} target="_blank" rel="noreferrer" className="inline-flex min-h-11 w-max items-center rounded-2xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700">
                          Open document
                        </a>
                      ) : null}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        </section>
      </main>
    </>
  );
}

