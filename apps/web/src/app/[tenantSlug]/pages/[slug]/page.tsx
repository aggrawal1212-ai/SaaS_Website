import Link from "next/link";
import { PublicEmptyState, PublicSkipLink } from "../../../../components/public-site/PublicAccessibility";
import {
  PublicInnerHero,
  PublicMetaGrid,
  PublicSectionCard,
  publicPrimaryButtonClass,
  publicSecondaryButtonClass,
} from "../../../../components/public-site/PublicPageShell";
import { PublicSiteHeader } from "../../../../components/public-site/PublicSiteHeader";
import { notFound } from "next/navigation";
import {
  fetchPublicPageDetail,
  fetchPublicSiteConfig,
  PUBLIC_PAGE_REVALIDATE_SECONDS,
} from "../../../../lib/public-site";
import { buildPublicPageMetadata } from "../../../../lib/public-metadata";
import { AcademicPageRenderer } from "./academic-page-renderers";

export const revalidate = 120;

interface Props {
  params: Promise<{ tenantSlug: string; slug: string }>;
  searchParams?: Promise<{ lang?: string }>;
}

export async function generateMetadata({ params, searchParams }: Props) {
  const { tenantSlug, slug } = await params;
  const { lang } = searchParams ? await searchParams : {};
  try {
    const [detail, siteConfig] = await Promise.all([
      fetchPublicPageDetail(tenantSlug, slug, lang),
      fetchPublicSiteConfig(tenantSlug),
    ]);
    return buildPublicPageMetadata(tenantSlug, detail, siteConfig);
  } catch {
    return { title: `${slug} | ${tenantSlug}` };
  }
}

export default async function PublicStructuredPage({ params, searchParams }: Props) {
  const { tenantSlug, slug } = await params;
  const { lang } = searchParams ? await searchParams : {};
  let detail;
  let siteConfig;
  try {
    [detail, siteConfig] = await Promise.all([
      fetchPublicPageDetail(tenantSlug, slug, lang),
      fetchPublicSiteConfig(tenantSlug),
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
          eyebrow={detail.schema.name}
          title={detail.page.title}
          description={detail.page.summary || "Official public information page published by the institution."}
          backHref={`/${tenantSlug}/pages`}
          backLabel="All public pages"
          maxWidthClass="max-w-6xl"
          stats={[
            { label: "Page type", value: detail.page.page_type_key.replaceAll("_", " ") },
            { label: "Status", value: detail.page.status },
            { label: "Fields", value: detail.rendered_blocks.length },
          ]}
        >
          <PublicMetaGrid
            items={[
              { label: "Institution", value: displayTitle },
              { label: "Section", value: detail.schema.name },
              {
                label: "Language",
                value: detail.language
                  ? detail.language.is_translated
                    ? `${detail.language.requested.toUpperCase()} translation`
                    : `${detail.language.default.toUpperCase()} content`
                  : "Default",
              },
            ]}
          />
        </PublicInnerHero>

        <section className="mx-auto grid max-w-6xl gap-8 px-4 sm:px-6 py-10 lg:grid-cols-[minmax(0,1fr)_20rem]">
          <article className="min-w-0">
            {detail.rendered_blocks.length || detail.page.content_body || detail.page.summary ? (
              <AcademicPageRenderer detail={detail} />
            ) : (
              <PublicEmptyState
                title="Page content is not available yet"
                description="This page is published, but detailed public content has not been added. Use the links here to browse other public information or contact the institution."
                align="center"
              >
                <Link className={publicPrimaryButtonClass} href={`/${tenantSlug}/pages`}>
                  Browse public pages
                </Link>
                <Link className={publicSecondaryButtonClass} href={`/${tenantSlug}/contact`}>
                  Contact institution
                </Link>
              </PublicEmptyState>
            )}
          </article>
          <aside className="space-y-4">
            <PublicSectionCard className="p-5">
              <p className="text-xs font-bold uppercase tracking-[0.25em] text-slate-400">
                Public page
              </p>
              <h2 className="mt-2 text-lg font-bold text-slate-950">
                Quick actions
              </h2>
              <div className="mt-4 grid gap-2 text-sm font-semibold">
                <Link className={publicPrimaryButtonClass} href={`/${tenantSlug}`}>
                  Back to homepage
                </Link>
                <Link className={publicSecondaryButtonClass} href={`/${tenantSlug}/search?q=${encodeURIComponent(detail.page.title)}`}>
                  Search related content
                </Link>
                <Link className={publicSecondaryButtonClass} href={`/${tenantSlug}/contact`}>
                  Contact institution
                </Link>
              </div>
            </PublicSectionCard>
            <PublicSectionCard className="p-5 text-sm text-slate-600">
              <p className="font-semibold text-slate-950">{displayTitle}</p>
              <p className="mt-2 leading-6">
                {siteConfig.tenant.address || siteConfig.tenant.city || siteConfig.tenant.state
                  ? [siteConfig.tenant.address, siteConfig.tenant.city, siteConfig.tenant.state].filter(Boolean).join(", ")
                  : "Address not published."}
              </p>
              {siteConfig.tenant.primary_email ? <p className="mt-2">Email: {siteConfig.tenant.primary_email}</p> : null}
              {siteConfig.tenant.primary_phone ? <p>Phone: {siteConfig.tenant.primary_phone}</p> : null}
            </PublicSectionCard>
          </aside>
        </section>
      </main>
    </>
  );
}

