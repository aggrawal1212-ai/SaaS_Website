import Link from "next/link";
import { notFound } from "next/navigation";
import { PublicEmptyState, PublicSkipLink } from "../../../components/public-site/PublicAccessibility";
import { PublicInnerHero, publicPrimaryButtonClass, publicSecondaryButtonClass } from "../../../components/public-site/PublicPageShell";
import { PublicSiteHeader } from "../../../components/public-site/PublicSiteHeader";
import {
  fetchPublicPages,
  fetchPublicSiteConfig,
  PUBLIC_PAGE_REVALIDATE_SECONDS,
} from "../../../lib/public-site";

export const revalidate = 120;

interface Props {
  params: Promise<{ tenantSlug: string }>;
  searchParams?: Promise<{ lang?: string }>;
}

export async function generateMetadata({ params }: Props) {
  const { tenantSlug } = await params;
  try {
    const siteConfig = await fetchPublicSiteConfig(tenantSlug);
    return {
      title: `Pages | ${siteConfig.website.site_title || siteConfig.tenant.name}`,
      description: `Public information pages for ${siteConfig.tenant.name}.`,
    };
  } catch {
    return { title: `Pages | ${tenantSlug}` };
  }
}

export default async function PublicPagesIndex({ params, searchParams }: Props) {
  const { tenantSlug } = await params;
  const { lang } = searchParams ? await searchParams : {};
  let siteConfig;
  let pages;
  try {
    [siteConfig, pages] = await Promise.all([
      fetchPublicSiteConfig(tenantSlug),
      fetchPublicPages(tenantSlug, lang),
    ]);
  } catch {
    notFound();
  }
  const theme = siteConfig.theme;
  const displayTitle = siteConfig.website.site_title || siteConfig.tenant.name;

  return (
    <>
      <PublicSkipLink />
      <main id="main-content" tabIndex={-1} className="min-h-screen bg-slate-50">
        <PublicSiteHeader
          tenantSlug={tenantSlug}
          institutionName={siteConfig.tenant.name}
          siteTitle={displayTitle}
          theme={theme}
          navigation={siteConfig.navigation}
          searchEnabled={Boolean(siteConfig.settings.search_enabled)}
          adminLoginEnabled
        />

        <PublicInnerHero
          tenantSlug={tenantSlug}
          theme={theme}
          eyebrow="Public information"
          title="Institution pages"
          description="Browse published academic, statutory, student-service, and institutional information pages."
          maxWidthClass="max-w-6xl"
          stats={[{ label: "Published pages", value: pages.length }]}
        />

        <section className="mx-auto max-w-6xl px-4 sm:px-6 py-10">
          {pages.length ? (
            <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
              {pages.map((page) => (
                <Link
                  key={page.slug}
                  href={`/${tenantSlug}/pages/${page.slug}`}
                  className="group rounded-3xl border border-slate-200 bg-white p-6 shadow-sm transition hover:-translate-y-1 hover:border-blue-200 hover:shadow-xl"
                >
                  <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-400">
                    {page.page_type_key.replaceAll("_", " ")}
                  </p>
                  <h2 className="mt-3 text-xl font-bold text-slate-950 group-hover:text-blue-700">
                    {page.title}
                  </h2>
                  <p className="mt-3 line-clamp-3 text-sm leading-6 text-slate-600">
                    {page.summary || page.content_body || "Open this page to view details."}
                  </p>
                  <span className="mt-5 inline-flex text-sm font-semibold text-blue-700">
                    Open page →
                  </span>
                </Link>
              ))}
            </div>
          ) : (
            <PublicEmptyState
              title="No published pages yet"
              description="The institution has not published public information pages yet. You can still check notices, disclosures, documents, or contact the institution."
              align="center"
            >
              <Link href={`/${tenantSlug}/notices`} className={publicPrimaryButtonClass}>
                View notices
              </Link>
              <Link href={`/${tenantSlug}/contact`} className={publicSecondaryButtonClass}>
                Contact institution
              </Link>
            </PublicEmptyState>
          )}
        </section>
      </main>
    </>
  );
}

