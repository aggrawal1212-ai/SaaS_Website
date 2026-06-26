import Link from "next/link";
import { PublicEmptyState, PublicSkipLink } from "../../../components/public-site/PublicAccessibility";
import {
  PublicInnerHero,
  PublicResultHeading,
  publicInputClass,
  publicPrimaryButtonClass,
} from "../../../components/public-site/PublicPageShell";
import { PublicSiteHeader } from "../../../components/public-site/PublicSiteHeader";
import { fetchPublicNoticePayload, fetchPublicSiteConfig, PUBLIC_PAGE_REVALIDATE_SECONDS, publicAssetUrl } from "../../../lib/public-site";
import { buildPublicListingMetadata, publicRobotsForConfig } from "../../../lib/public-metadata";

export const revalidate = 120;

interface PageProps {
  params: Promise<{ tenantSlug: string }>;
  searchParams: Promise<{ category?: string; notice_type?: string; q?: string }>;
}

const noticeTypeLabels: Record<string, string> = {
  circular: "Circular",
  notice: "Notice",
  announcement: "Announcement",
  job_opening: "Job opening",
  tender: "Tender",
  exam: "Exam",
  admission: "Admission",
  other: "Other",
};

const noticeTypeFilters = [
  { value: "", label: "All types" },
  { value: "notice", label: "Notices" },
  { value: "circular", label: "Circulars" },
  { value: "announcement", label: "Announcements" },
  { value: "admission", label: "Admissions" },
  { value: "exam", label: "Exams" },
  { value: "tender", label: "Tenders" },
  { value: "job_opening", label: "Jobs" },
];

function buildNoticeQuery(params: { category?: string; noticeType?: string; q?: string }) {
  const query = new URLSearchParams();
  if (params.category) query.set("category", params.category);
  if (params.noticeType) query.set("notice_type", params.noticeType);
  if (params.q) query.set("q", params.q);
  const value = query.toString();
  return value ? `?${value}` : "";
}

export async function generateMetadata({ params }: PageProps) {
  const { tenantSlug } = await params;
  try {
    const siteConfig = await fetchPublicSiteConfig(tenantSlug);
    return buildPublicListingMetadata(
      tenantSlug,
      "notices",
      "Public notices",
      "Public notices, circulars, announcements, admission updates, tenders and exam notices.",
      siteConfig.public_urls?.canonical_base_url,
      publicRobotsForConfig(siteConfig),
    );
  } catch {
    return buildPublicListingMetadata(tenantSlug, "notices", "Public notices", "Public notices, circulars, announcements, and job openings.");
  }
}

export default async function PublicNoticesPage({ params, searchParams }: PageProps) {
  const { tenantSlug } = await params;
  const { category, notice_type: noticeType, q } = await searchParams;
  const [siteConfig, payload] = await Promise.all([
    fetchPublicSiteConfig(tenantSlug),
    fetchPublicNoticePayload(tenantSlug, { category, noticeType, q }),
  ]);
  const notices = payload.results;
  const activeCategory = payload.categories.find((item) => item.key === category);
  const urgentCount = notices.filter((item) => item.is_urgent).length;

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
          eyebrow="Institution updates"
          title="Public notices"
          description="Published circulars, announcements, admission updates, job openings, tenders, exam notices and urgent alerts."
          stats={[
            { label: "Notices", value: notices.length },
            { label: "Urgent", value: urgentCount, tone: urgentCount ? "warning" : "neutral" },
            { label: "Categories", value: payload.categories.length },
          ]}
        >
          <form action={`/${tenantSlug}/notices`}>
            {category ? <input type="hidden" name="category" value={category} aria-label="Notice category" /> : null}
            <label className="text-xs font-bold uppercase tracking-wide text-slate-500" htmlFor="notice-search">Search notices</label>
            <div className="mt-2 grid gap-2 sm:grid-cols-[1fr_auto]">
              <input id="notice-search" name="q" defaultValue={q ?? ""} placeholder="Search title, body or category" className={publicInputClass} />
              <button className={publicPrimaryButtonClass} type="submit">Search</button>
            </div>
            <select name="notice_type" aria-label="Filter by notice type" defaultValue={noticeType ?? ""} className={`${publicInputClass} mt-2 w-full`}>
              {noticeTypeFilters.map((item) => <option key={item.value || "all"} value={item.value}>{item.label}</option>)}
            </select>
          </form>
        </PublicInnerHero>

        <section className="mx-auto grid max-w-7xl gap-6 px-4 sm:px-6 py-8 lg:grid-cols-[280px_1fr]">
          <aside aria-label="Notice categories" className="h-max rounded-3xl border border-slate-200 bg-white p-4 shadow-sm lg:sticky lg:top-36">
            <h2 className="px-2 text-sm font-bold text-slate-950">Notice categories</h2>
            <div className="mt-4 space-y-2">
              <Link href={`/${tenantSlug}/notices${buildNoticeQuery({ noticeType, q })}`} className={`block rounded-2xl px-3 py-2 text-sm font-semibold ${!category ? "bg-blue-600 text-white" : "text-slate-700 hover:bg-slate-100"}`}>
                All notices
              </Link>
              {payload.categories.map((item) => (
                <Link key={item.key} href={`/${tenantSlug}/notices${buildNoticeQuery({ category: item.key, noticeType, q })}`} className={`block rounded-2xl px-3 py-2 text-sm font-semibold ${category === item.key ? "bg-blue-600 text-white" : "text-slate-700 hover:bg-slate-100"}`}>
                  <span>{item.name}</span>
                  <span className="ml-2 text-xs opacity-70">{item.notice_count}</span>
                </Link>
              ))}
            </div>
          </aside>

          <section>
            <PublicResultHeading
              title={activeCategory ? activeCategory.name : "All public notices"}
              description={activeCategory?.description || "Only published and currently valid notices are shown."}
              countLabel={`${notices.length} result${notices.length === 1 ? "" : "s"}`}
            >
              <span className="rounded-2xl border border-amber-100 bg-amber-50 px-4 py-3 text-sm font-semibold text-amber-800">{urgentCount} urgent</span>
            </PublicResultHeading>

            {!notices.length && (
              <PublicEmptyState
                title="No public notices available"
                description={activeCategory ? "No public notices are currently published in this selected category or search." : "The institution has not published public notices yet."}
              />
            )}

            <div className="space-y-4">
              {notices.map((notice, index) => (
                <article key={`${notice.title}-${notice.published_at}-${index}`} id={notice.id ? `notice-${notice.id}` : `notice-${index}`} className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md">
                  <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        {notice.is_urgent ? <span className="rounded-full bg-red-50 px-3 py-1 text-xs font-semibold text-red-700">Urgent</span> : null}
                        {notice.category_name ? <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">{notice.category_name}</span> : null}
                      </div>
                      <h3 className="mt-3 overflow-wrap-anywhere text-xl font-semibold text-slate-950">{notice.title}</h3>
                    </div>
                    <span className="w-max rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700">
                      {noticeTypeLabels[notice.notice_type] ?? notice.notice_type}
                    </span>
                  </div>
                  {notice.body && <p className="mt-4 whitespace-pre-line leading-7 text-slate-700">{notice.body}</p>}
                  {notice.file_url ? (
                    <a href={publicAssetUrl(notice.file_url)} target="_blank" rel="noreferrer" className="mt-4 inline-flex min-h-11 items-center rounded-xl border border-blue-200 px-3 py-2 text-sm font-semibold text-blue-700 hover:bg-blue-50">
                      Open attachment{notice.file_name ? `: ${notice.file_name}` : ""}
                    </a>
                  ) : null}
                  <p className="mt-5 text-xs text-slate-400">
                    {notice.published_at ? `Published ${new Date(notice.published_at).toLocaleDateString()}` : "Published date not available"}
                    {notice.expires_at ? ` · Valid until ${new Date(notice.expires_at).toLocaleDateString()}` : ""}
                  </p>
                </article>
              ))}
            </div>
          </section>
        </section>
      </main>
    </>
  );
}

