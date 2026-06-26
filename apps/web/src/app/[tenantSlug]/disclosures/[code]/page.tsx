import Link from "next/link";
import { PublicSkipLink } from "../../../../components/public-site/PublicAccessibility";
import { PublicDisclosureItemCard } from "../../../../components/public-site/PublicDisclosureItemCard";
import {
  PublicInnerHero,
  PublicMetaGrid,
  PublicSectionCard,
  publicPrimaryButtonClass,
  publicSecondaryButtonClass,
} from "../../../../components/public-site/PublicPageShell";
import { PublicSiteHeader } from "../../../../components/public-site/PublicSiteHeader";
import { fetchPublicDisclosureDetail, fetchPublicSiteConfig, PUBLIC_PAGE_REVALIDATE_SECONDS } from "../../../../lib/public-site";
import type { Metadata } from "next";
import { publicRobotsForConfig } from "../../../../lib/public-metadata";

export const revalidate = 120;

interface PageProps {
  params: Promise<{ tenantSlug: string; code: string }>;
}

function formatDate(value: string | null | undefined) {
  if (!value) return "Not available";
  return new Date(value).toLocaleDateString();
}

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const { tenantSlug, code } = await params;
  const [payload, siteConfig] = await Promise.all([
    fetchPublicDisclosureDetail(tenantSlug, code),
    fetchPublicSiteConfig(tenantSlug),
  ]);
  const title = `${payload.item.title} | UGC disclosure`;
  const description = payload.item.content_body
    ? payload.item.content_body.replace(/\s+/g, " ").slice(0, 157)
    : `Published disclosure item ${payload.item.code} for ${payload.tenant.name}.`;
  return {
    title,
    description,
    robots: publicRobotsForConfig(siteConfig),
    alternates: { canonical: payload.item.public_url },
    openGraph: {
      title,
      description,
      type: "article",
      url: payload.item.public_url,
    },
  };
}

export default async function PublicDisclosureDetailPage({ params }: PageProps) {
  const { tenantSlug, code } = await params;
  const [payload, siteConfig] = await Promise.all([
    fetchPublicDisclosureDetail(tenantSlug, code),
    fetchPublicSiteConfig(tenantSlug),
  ]);
  const freshness = payload.item.freshness;
  const needsReview = freshness?.status === "overdue" || freshness?.status === "due_soon";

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
          eyebrow="UGC public disclosure"
          title={payload.item.title}
          description={
            <>
              Official disclosure item under <strong>{payload.section.name}</strong>. This permalink is intended for public reference and institutional transparency.
            </>
          }
          backHref={`/${tenantSlug}/disclosures#${payload.section.code}`}
          backLabel="All UGC disclosures"
          stats={[
            { label: "Code", value: payload.item.code },
            { label: "Section", value: payload.section.code },
            { label: "Status", value: payload.item.status === "not_applicable" ? "Not applicable" : "Published", tone: payload.item.status === "not_applicable" ? "warning" : "success" },
          ]}
        >
          <PublicMetaGrid
            items={[
              { label: "Institution", value: payload.tenant.name },
              { label: "Last public update", value: formatDate(payload.item.published_at) },
              { label: "Last reviewed", value: formatDate(payload.item.last_reviewed_at) },
              { label: "Next review", value: formatDate(payload.item.next_review_due_at) },
            ]}
          />
          {needsReview ? (
            <div className="mt-4 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
              <p className="font-bold">Review status: {freshness.label}</p>
              <p className="mt-1 leading-6">This published item remains visible while the institution reviews its disclosure cycle.</p>
            </div>
          ) : null}
        </PublicInnerHero>

        <section className="mx-auto max-w-5xl px-4 sm:px-6 py-8">
          <PublicSectionCard className="p-2">
            <PublicDisclosureItemCard item={payload.item} showPermalink={false} />
          </PublicSectionCard>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link className={publicSecondaryButtonClass} href={payload.item.section_url}>
              Open section
            </Link>
            <Link className={publicSecondaryButtonClass} href={`/${tenantSlug}/contact`}>
              Contact institution
            </Link>
            <Link className={publicPrimaryButtonClass} href={`/${tenantSlug}/search?q=${encodeURIComponent(payload.item.code)}`}>
              Search this disclosure
            </Link>
          </div>
        </section>
      </main>
    </>
  );
}

