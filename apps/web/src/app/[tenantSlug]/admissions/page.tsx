import Link from "next/link";
import { PublicEmptyState, PublicSkipLink } from "../../../components/public-site/PublicAccessibility";
import { PublicInnerHero } from "../../../components/public-site/PublicPageShell";
import { PublicSiteHeader } from "../../../components/public-site/PublicSiteHeader";
import {
  fetchPublicPageDetail,
  fetchPublicSiteConfig,
  PUBLIC_PAGE_REVALIDATE_SECONDS,
  type PublicStructuredPageDetail,
} from "../../../lib/public-site";
import { buildPublicListingMetadata, buildPublicPageMetadata, publicRobotsForConfig } from "../../../lib/public-metadata";
import { AcademicPageRenderer } from "../pages/[slug]/academic-page-renderers";

export const revalidate = 120;

interface Props {
  params: Promise<{ tenantSlug: string }>;
  searchParams?: Promise<{ lang?: string }>;
}

async function fetchAdmissionsDetail(tenantSlug: string, lang?: string): Promise<PublicStructuredPageDetail | null> {
  try {
    return await fetchPublicPageDetail(tenantSlug, "admissions", lang);
  } catch {
    return null;
  }
}

export async function generateMetadata({ params, searchParams }: Props) {
  const { tenantSlug } = await params;
  const { lang } = searchParams ? await searchParams : {};
  try {
    const [siteConfig, detail] = await Promise.all([
      fetchPublicSiteConfig(tenantSlug),
      fetchAdmissionsDetail(tenantSlug, lang),
    ]);
    if (detail) return buildPublicPageMetadata(tenantSlug, detail, siteConfig);
    return buildPublicListingMetadata(
      tenantSlug,
      "admissions",
      "Admissions",
      "Public admission link, dates, notices, brochure/document links, and contact information.",
      siteConfig.public_urls?.canonical_base_url,
      publicRobotsForConfig(siteConfig),
    );
  } catch {
    return buildPublicListingMetadata(
      tenantSlug,
      "admissions",
      "Admissions",
      "Public admission link, dates, notices, brochure/document links, and contact information.",
    );
  }
}

export default async function PublicAdmissionsPage({ params, searchParams }: Props) {
  const { tenantSlug } = await params;
  const { lang } = searchParams ? await searchParams : {};
  const [siteConfig, detail] = await Promise.all([
    fetchPublicSiteConfig(tenantSlug),
    fetchAdmissionsDetail(tenantSlug, lang),
  ]);
  const theme = siteConfig.theme;
  const displayTitle = siteConfig.website.site_title || siteConfig.tenant.name;

  return (
    <>
      <PublicSkipLink />
      <main id="main-content" tabIndex={-1} className="min-h-screen bg-slate-50" style={{ fontFamily: theme.font_family }}>
        <PublicSiteHeader
          tenantSlug={tenantSlug}
          institutionName={siteConfig.tenant.name}
          siteTitle={displayTitle}
          theme={theme}
          navigation={siteConfig.navigation}
          searchEnabled={Boolean(siteConfig.settings.search_enabled)}
        />

        <PublicInnerHero
          tenantSlug={tenantSlug}
          theme={theme}
          eyebrow="Admissions"
          title="Admissions information"
          description="Public admission information only: links, important dates, notices, brochure/document links and contact details."
          maxWidthClass="max-w-6xl"
        >
          <div className="grid gap-2 text-sm font-semibold">
            <Link className="inline-flex min-h-11 items-center justify-center rounded-xl bg-blue-700 px-4 py-3 text-center text-white hover:bg-blue-800" href={`/${tenantSlug}/notices?notice_type=admission`}>
              Admission notices
            </Link>
            <Link className="inline-flex min-h-11 items-center justify-center rounded-xl border border-slate-200 px-4 py-3 text-center text-slate-700 hover:bg-slate-50" href={`/${tenantSlug}/documents`}>
              Brochures and documents
            </Link>
            <Link className="inline-flex min-h-11 items-center justify-center rounded-xl border border-slate-200 px-4 py-3 text-center text-slate-700 hover:bg-slate-50" href={`/${tenantSlug}/contact`}>
              Contact office
            </Link>
          </div>
        </PublicInnerHero>

        <section className="mx-auto max-w-6xl px-4 sm:px-6 py-8">
          {detail ? (
            <AcademicPageRenderer detail={detail} />
          ) : (
            <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
              <PublicEmptyState
                title="Admissions information has not been published yet"
                description="Admission link, dates, notices, brochure/document links and admission contact details have not been published yet. Use the official contact and notices links below."
              />
              <aside className="h-max rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="text-lg font-bold text-slate-950">Useful public links</h2>
                <div className="mt-4 grid gap-2">
                  <Link className="inline-flex min-h-11 items-center rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:border-blue-300 hover:bg-blue-50" href={`/${tenantSlug}/notices?notice_type=admission`}>
                    Admission notices
                  </Link>
                  <Link className="inline-flex min-h-11 items-center rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:border-blue-300 hover:bg-blue-50" href={`/${tenantSlug}/documents`}>
                    Brochures and documents
                  </Link>
                  <Link className="inline-flex min-h-11 items-center rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:border-blue-300 hover:bg-blue-50" href={`/${tenantSlug}/contact`}>
                    Contact office
                  </Link>
                </div>
              </aside>
            </div>
          )}
        </section>
      </main>
    </>
  );
}

