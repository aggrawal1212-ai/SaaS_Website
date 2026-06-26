import Link from "next/link";
import { notFound } from "next/navigation";
import { PublicSkipLink } from "../../components/public-site/PublicAccessibility";
import {
  PublicOptimizedImage,
  PUBLIC_IMAGE_SIZE_HINTS,
} from "../../components/public-site/PublicOptimizedImage";
import { PublicSiteHeader } from "../../components/public-site/PublicSiteHeader";
import type { ReactNode } from "react";
import {
  fetchPublicHomeData,
  fetchPublicSiteConfig,
  PUBLIC_PAGE_REVALIDATE_SECONDS,
  groupDisclosuresBySection,
  type PublicHomeData,
  type PublicHomepageSection,
  type PublicNavigationTreeItem,
  type PublicSiteConfig,
} from "../../lib/public-site";
import { normalizePublicHref } from "../../lib/public-routes";
import { buildPublicHomeMetadata } from "../../lib/public-metadata";

export const revalidate = 120;

interface TenantPageProps {
  params: Promise<{ tenantSlug: string }>;
}

type Theme = PublicSiteConfig["theme"];

export async function generateMetadata({ params }: TenantPageProps) {
  const { tenantSlug } = await params;
  try {
    const siteConfig = await fetchPublicSiteConfig(tenantSlug);
    return buildPublicHomeMetadata(tenantSlug, siteConfig);
  } catch {
    return {
      title: `${tenantSlug} | HEI Public Site`,
      description:
        "Public website and UGC self-disclosure information for the institution.",
    };
  }
}

function stringValue(value: unknown, fallback = ""): string {
  return typeof value === "string" && value.trim() ? value : fallback;
}

function itemUrl(item: Record<string, unknown>, fallback: string): string {
  return stringValue(item.public_url, stringValue(item.url, fallback));
}

function sectionItems(
  section: PublicHomepageSection,
): Array<Record<string, unknown>> {
  const renderedItems = section.rendered_content?.items;
  if (Array.isArray(renderedItems)) return renderedItems;
  const contentItems = section.content.items;
  if (Array.isArray(contentItems))
    return contentItems.filter(
      (item): item is Record<string, unknown> =>
        typeof item === "object" && item !== null && !Array.isArray(item),
    );
  const slides = section.content.slides;
  if (Array.isArray(slides))
    return slides.filter(
      (item): item is Record<string, unknown> =>
        typeof item === "object" && item !== null && !Array.isArray(item),
    );
  const stats = section.content.stats;
  if (Array.isArray(stats))
    return stats.filter(
      (item): item is Record<string, unknown> =>
        typeof item === "object" && item !== null && !Array.isArray(item),
    );
  return [];
}

function themeTint(color: string, alpha = "14"): string {
  return color.startsWith("#") ? `${color}${alpha}` : "rgba(37, 99, 235, 0.08)";
}

function SectionShell({
  section,
  children,
}: {
  section: PublicHomepageSection;
  children: ReactNode;
}) {
  return (
    <section className="mx-auto max-w-7xl px-4 sm:px-6 py-7">
      <div className="overflow-hidden rounded-[2rem] border border-slate-200 bg-white shadow-sm shadow-slate-950/5">
        <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50 to-white px-4 py-5">
          <p className="text-xs font-semibold uppercase tracking-[0.25em] text-slate-400">
            {section.section_type.replaceAll("_", " ")}
          </p>
          <h2 className="mt-1 text-2xl font-bold tracking-tight text-slate-950">
            {section.title || section.section_key}
          </h2>
          {section.subtitle ? (
            <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">
              {section.subtitle}
            </p>
          ) : null}
        </div>
        <div className="p-6">{children}</div>
      </div>
    </section>
  );
}

function renderLink(
  label: string,
  url: string,
  className: string,
  tenantSlug: string,
  opensNewTab = false,
) {
  const href = normalizePublicHref(url, tenantSlug);
  if (href.startsWith("http") || href.startsWith("mailto:") || href.startsWith("tel:")) {
    return (
      <a
        className={className}
        href={href}
        target={opensNewTab ? "_blank" : undefined}
        rel={opensNewTab ? "noreferrer" : undefined}
      >
        {label}
      </a>
    );
  }
  return (
    <Link className={className} href={href}>
      {label}
    </Link>
  );
}

function TopNoticeStrip({ data, tenantSlug, theme }: { data: PublicHomeData; tenantSlug: string; theme: Theme }) {
  const urgent = data.notices.find((notice) => notice.is_urgent);
  const latest = urgent ?? data.notices[0];
  if (!latest) return null;
  return (
    <section className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-3 text-sm md:flex-row md:items-center md:justify-between">
        <div className="flex min-w-0 items-center gap-3">
          <span
            className="rounded-full px-3 py-1 text-xs font-bold uppercase tracking-wide"
            style={{ backgroundColor: themeTint(theme.accent_color, "22"), color: theme.secondary_color }}
          >
            {urgent ? "Urgent notice" : "Latest notice"}
          </span>
          <p className="min-w-0 truncate font-medium text-slate-800">
            {latest.title}
          </p>
        </div>
        <Link
          href={`/${tenantSlug}/notices`}
          className="w-max rounded-full px-3 py-1 text-xs font-bold uppercase tracking-wide hover:bg-slate-100"
          style={{ color: theme.primary_color }}
        >
          View notices
        </Link>
      </div>
    </section>
  );
}

function HeroSection({
  section,
  data,
  theme,
  tenantSlug,
}: {
  section?: PublicHomepageSection;
  data: PublicHomeData;
  theme: Theme;
  tenantSlug: string;
}) {
  const items = section ? sectionItems(section) : [];
  const firstSlide = items[0] ?? {};
  const title = stringValue(
    firstSlide.title,
    section?.title ||
      data.homepage.website.site_title ||
      data.contact.institution.name,
  );
  const summary = stringValue(
    firstSlide.summary,
    section?.subtitle ||
      data.homepage.website.tagline ||
      [
        data.contact.institution.address,
        data.contact.institution.city,
        data.contact.institution.state,
      ]
        .filter(Boolean)
        .join(", ") ||
      "Official public information, notices, documents and statutory disclosures.",
  );
  const heroImageUrl = stringValue(
    firstSlide.image_url,
    stringValue(firstSlide.image, ""),
  );
  const stats = [
    { label: "Public notices", value: String(data.notices.length) },
    { label: "UGC items", value: String(data.disclosureSummary.total_public_items) },
    { label: "Site pages", value: String(data.pages.length) },
  ];
  const quickActions = [
    { label: "Admissions", href: `/${tenantSlug}/admissions` },
    { label: "UGC disclosures", href: `/${tenantSlug}/disclosures` },
    { label: "Notices", href: `/${tenantSlug}/notices` },
    { label: "Contact directory", href: `/${tenantSlug}/contact` },
  ];

  return (
    <section className="mx-auto max-w-7xl px-4 sm:px-6 py-8">
      <div className="overflow-hidden rounded-[2.25rem] border border-slate-200 bg-white shadow-xl shadow-slate-950/10">
        <div className="grid gap-0 lg:grid-cols-[1.12fr_0.88fr]">
          <div
            className="relative overflow-hidden p-8 text-white md:p-12"
            style={{
              background: `linear-gradient(135deg, ${theme.secondary_color} 0%, ${theme.primary_color} 72%, ${theme.accent_color} 130%)`,
            }}
          >
            <div className="absolute -right-24 -top-24 h-72 w-72 rounded-full bg-white/10" />
            <div className="absolute -bottom-28 left-12 h-64 w-64 rounded-full bg-white/10" />
            <div className="relative">
              <p
                className="text-sm font-semibold uppercase tracking-[0.3em]"
                style={{ color: theme.accent_color }}
              >
                Official institutional website
              </p>
              <h1 className="mt-5 max-w-4xl text-3xl font-bold tracking-tight sm:text-4xl md:text-6xl">
                {title}
              </h1>
              <p className="mt-5 max-w-3xl text-base leading-8 text-slate-100 md:text-lg">
                {summary}
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                <Link
                  className="inline-flex min-h-11 items-center justify-center rounded-xl bg-white px-4 py-2 text-sm font-semibold text-slate-950 shadow-sm hover:bg-blue-50"
                  href={`/${tenantSlug}/disclosures`}
                >
                  UGC disclosures
                </Link>
                <Link
                  className="inline-flex min-h-11 items-center justify-center rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10"
                  href={`/${tenantSlug}/notices`}
                >
                  Latest notices
                </Link>
              </div>
              <div className="mt-9 grid gap-3 sm:grid-cols-3">
                {stats.map((stat) => (
                  <div key={stat.label} className="rounded-2xl border border-white/15 bg-white/10 p-4 backdrop-blur">
                    <p className="text-2xl font-bold">{stat.value}</p>
                    <p className="mt-1 text-xs font-semibold uppercase tracking-wide text-slate-200">{stat.label}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
          <div className="bg-slate-50 p-6 sm:p-8 md:p-12">
            <div className="overflow-hidden rounded-[2rem] border border-slate-200 bg-white p-4 shadow-sm">
              {heroImageUrl ? (
                <PublicOptimizedImage
                  src={heroImageUrl}
                  alt={stringValue(firstSlide.alt_text, title)}
                  className="h-64 w-full rounded-[1.5rem] object-cover"
                  width={820}
                  height={520}
                  sizes={PUBLIC_IMAGE_SIZE_HINTS.hero}
                  priority
                />
              ) : theme.logo_url ? (
                <div className="flex h-64 items-center justify-center rounded-[1.5rem] bg-slate-100">
                  <PublicOptimizedImage
                    src={theme.logo_url}
                    alt={`${data.contact.institution.name} logo`}
                    className="h-28 w-28 rounded-3xl bg-white object-contain p-3 shadow-sm"
                    width={112}
                    height={112}
                    sizes={PUBLIC_IMAGE_SIZE_HINTS.logo}
                    priority
                  />
                </div>
              ) : (
                <div className="flex h-64 items-center justify-center rounded-[1.5rem] bg-slate-100 text-5xl font-black text-slate-300">
                  {title.slice(0, 1).toUpperCase()}
                </div>
              )}
            </div>
            <div className="mt-5 grid gap-3 sm:grid-cols-2">
              {quickActions.map((action) => (
                <Link
                  key={action.href}
                  href={action.href}
                  className="flex min-h-16 items-center rounded-2xl border border-slate-200 bg-white p-4 text-sm font-bold text-slate-900 shadow-sm hover:-translate-y-0.5 hover:shadow-md"
                >
                  {action.label}
                </Link>
              ))}
            </div>
            <div className="mt-5 grid gap-3">
              <MiniInfo
                label="Email"
                value={data.contact.institution.email || "Not published"}
              />
              <MiniInfo
                label="Phone"
                value={data.contact.institution.phone || "Not published"}
              />
              <MiniInfo
                label="Location"
                value={
                  [
                    data.contact.institution.city,
                    data.contact.institution.state,
                  ]
                    .filter(Boolean)
                    .join(", ") || "Not published"
                }
              />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

function MiniInfo({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
        {label}
      </p>
      <p className="mt-1 text-sm font-semibold text-slate-900">{value}</p>
    </div>
  );
}

function QuickLinksSection({
  section,
  data,
  tenantSlug,
}: {
  section: PublicHomepageSection;
  data: PublicHomeData;
  tenantSlug: string;
}) {
  const manualQuickLinks = sectionItems(section);
  const sourceQuickLinks =
    data.homepage.quick_link_groups.find((group) => group.area === "homepage")
      ?.links ?? [];
  const homepageQuickLinks = manualQuickLinks.length
    ? manualQuickLinks.map((item, index) => ({
        label: stringValue(item.label, stringValue(item.title, "Quick link")),
        url: stringValue(item.url, "#"),
        id: stringValue(item.id, `manual-${index}`),
      }))
    : sourceQuickLinks;
  return (
    <SectionShell section={section}>
      <div className="grid gap-3 md:grid-cols-5">
        {homepageQuickLinks.slice(0, 10).map((link) => (
          <Link
            key={`${link.label}-${link.url}`}
            href={normalizePublicHref(link.url, tenantSlug)}
            className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm font-semibold text-slate-800 shadow-sm transition hover:-translate-y-0.5 hover:border-blue-300 hover:bg-white hover:text-blue-700 hover:shadow-md"
          >
            {link.label}
          </Link>
        ))}
        {!homepageQuickLinks.length ? (
          <p className="text-sm text-slate-500">
            No quick links are published yet.
          </p>
        ) : null}
      </div>
    </SectionShell>
  );
}

function NoticeSection({
  section,
  tenantSlug,
  theme,
}: {
  section: PublicHomepageSection;
  tenantSlug: string;
  theme: Theme;
}) {
  const items = sectionItems(section);
  return (
    <SectionShell section={section}>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {items.slice(0, 9).map((item, index) => (
          <Link
            key={`${stringValue(item.title, "notice")}-${index}`}
            href={normalizePublicHref(itemUrl(item, `/${tenantSlug}/notices`), tenantSlug)}
            className="rounded-2xl border border-slate-200 p-4 transition hover:-translate-y-0.5 hover:shadow-md"
            style={{ borderColor: `${theme.primary_color}33` }}
          >
            <p className="text-sm font-semibold text-slate-950">
              {stringValue(item.title, "Notice")}
            </p>
            <p className="mt-2 line-clamp-3 text-sm leading-6 text-slate-600">
              {stringValue(item.summary, "Open notice list for details.")}
            </p>
          </Link>
        ))}
        {!items.length ? (
          <p className="text-sm text-slate-500">No published notices.</p>
        ) : null}
      </div>
    </SectionShell>
  );
}

function DisclosureSection({
  section,
  tenantSlug,
  data,
  theme,
}: {
  section: PublicHomepageSection;
  tenantSlug: string;
  data: PublicHomeData;
  theme: Theme;
}) {
  const items = sectionItems(section);
  const grouped = groupDisclosuresBySection(data.disclosures);
  return (
    <SectionShell section={section}>
      <div className="mb-5 flex flex-wrap gap-3">
        <Link
          href={`/${tenantSlug}/disclosures`}
          className="rounded-full px-4 py-2 text-sm font-semibold"
          style={{
            backgroundColor: `${theme.primary_color}15`,
            color: theme.primary_color,
          }}
        >
          {data.disclosureSummary.total_public_items} public items
        </Link>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {(items.length
          ? items
          : grouped.map(
              (group): Record<string, unknown> => ({
                title: group.sectionName,
                code: group.sectionCode,
                url: `/${tenantSlug}/disclosures#${group.sectionCode}`,
              }),
            )
        )
          .slice(0, 9)
          .map((item, index) => (
            <Link
              key={`${stringValue(item["code"], "disclosure")}-${index}`}
              href={normalizePublicHref(itemUrl(item, `/${tenantSlug}/disclosures`), tenantSlug)}
              className="rounded-2xl border border-slate-200 p-4 hover:bg-slate-50"
            >
              <p className="font-medium text-slate-900">
                {stringValue(
                  item["title"],
                  stringValue(item["section_name"], "Disclosure"),
                )}
              </p>
              <p className="mt-1 text-xs uppercase tracking-wide text-slate-500">
                {stringValue(item["code"], stringValue(item["section"], "UGC"))}
              </p>
            </Link>
          ))}
        {!items.length && !grouped.length ? (
          <p className="text-sm text-slate-500">
            No published disclosures yet.
          </p>
        ) : null}
      </div>
    </SectionShell>
  );
}

function GallerySection({ section }: { section: PublicHomepageSection }) {
  const items = sectionItems(section);
  return (
    <SectionShell section={section}>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {items.slice(0, 8).map((item, index) => {
          const url = stringValue(
            item.image_url,
            stringValue(item.url, stringValue(item.image, "")),
          );
          return (
            <figure
              key={`${url}-${index}`}
              className="overflow-hidden rounded-2xl border border-slate-200 bg-slate-50"
            >
              {url ? (
                <PublicOptimizedImage
                  src={url}
                  alt={stringValue(
                    item.alt_text,
                    stringValue(item.caption, "Campus image"),
                  )}
                  className="h-44 w-full object-cover"
                  width={480}
                  height={264}
                  sizes={PUBLIC_IMAGE_SIZE_HINTS.galleryStrip}
                />
              ) : (
                <div className="h-44 bg-slate-200" />
              )}
              <figcaption className="p-3 text-sm font-medium text-slate-700">
                {stringValue(
                  item.caption,
                  stringValue(item.album, "Campus gallery"),
                )}
              </figcaption>
            </figure>
          );
        })}
        {!items.length ? (
          <p className="text-sm text-slate-500">No published gallery images.</p>
        ) : null}
      </div>
    </SectionShell>
  );
}

function GenericSection({ section }: { section: PublicHomepageSection }) {
  const items = sectionItems(section);
  const html =
    section.section_type === "custom_html_limited"
      ? stringValue(section.content.html, "")
      : "";
  return (
    <SectionShell section={section}>
      {html ? (
        <div
          className="prose public-scroll-x max-w-none"
          dangerouslySetInnerHTML={{ __html: html }}
        />
      ) : null}
      {items.length ? (
        <div className="grid gap-3 md:grid-cols-3">
          {items.slice(0, 9).map((item, index) => (
            <div
              key={`${stringValue(item.label, stringValue(item.title, "item"))}-${index}`}
              className="rounded-2xl border border-slate-200 bg-slate-50 p-4"
            >
              <p className="text-2xl font-bold text-slate-950">
                {stringValue(item.value, "")}
              </p>
              <p className="mt-1 text-sm font-medium text-slate-700">
                {stringValue(item.label, stringValue(item.title, "Item"))}
              </p>
              {stringValue(item.summary, "") ? (
                <p className="mt-2 text-sm text-slate-500">
                  {stringValue(item.summary)}
                </p>
              ) : null}
            </div>
          ))}
        </div>
      ) : !html ? (
        <p className="text-sm text-slate-500">
          This section has no published content yet.
        </p>
      ) : null}
    </SectionShell>
  );
}

function RenderHomepageSection({
  section,
  data,
  tenantSlug,
  theme,
}: {
  section: PublicHomepageSection;
  data: PublicHomeData;
  tenantSlug: string;
  theme: Theme;
}) {
  if (section.section_type === "hero_slider") return null;
  if (section.section_type === "quick_links")
    return <QuickLinksSection section={section} data={data} tenantSlug={tenantSlug} />;
  if (
    section.section_type === "notice_ticker" ||
    section.source_type === "notices"
  )
    return (
      <NoticeSection section={section} tenantSlug={tenantSlug} theme={theme} />
    );
  if (
    section.section_type === "document_list" ||
    section.source_type === "disclosures"
  )
    return (
      <DisclosureSection
        section={section}
        tenantSlug={tenantSlug}
        data={data}
        theme={theme}
      />
    );
  if (
    section.section_type === "gallery_strip" ||
    section.source_type === "gallery"
  )
    return <GallerySection section={section} />;
  return <GenericSection section={section} />;
}

export default async function TenantPublicPage({ params }: TenantPageProps) {
  const { tenantSlug } = await params;

  try {
    const data = await fetchPublicHomeData(tenantSlug);
    const theme = data.siteConfig.theme;
    const heroSection =
      data.homepage.sections.find(
        (section) => section.section_type === "hero_slider",
      ) ?? data.homepage.sections[0];
    const footerColumns = data.homepage.footer;
    const navigation = data.homepage.navigation.length
      ? data.homepage.navigation
      : data.siteConfig.navigation.length
        ? data.siteConfig.navigation
        : [
            {
              id: "home",
              parent: null,
              menu_area: "main",
              label: "Home",
              label_i18n: {},
              url: `/${tenantSlug}`,
              link_type: "internal",
              icon_key: "",
              audience: "public",
              module_dependency: "",
              permission_visibility: "",
              sequence: 1,
              opens_new_tab: false,
              children: [],
            },
            {
              id: "disclosures",
              parent: null,
              menu_area: "main",
              label: "UGC disclosures",
              label_i18n: {},
              url: `/${tenantSlug}/disclosures`,
              link_type: "internal",
              icon_key: "",
              audience: "public",
              module_dependency: "",
              permission_visibility: "",
              sequence: 2,
              opens_new_tab: false,
              children: [],
            },
            {
              id: "notices",
              parent: null,
              menu_area: "main",
              label: "Notices",
              label_i18n: {},
              url: `/${tenantSlug}/notices`,
              link_type: "internal",
              icon_key: "",
              audience: "public",
              module_dependency: "",
              permission_visibility: "",
              sequence: 3,
              opens_new_tab: false,
              children: [],
            },
            {
              id: "documents",
              parent: null,
              menu_area: "main",
              label: "Documents",
              label_i18n: {},
              url: `/${tenantSlug}/documents`,
              link_type: "internal",
              icon_key: "",
              audience: "public",
              module_dependency: "",
              permission_visibility: "",
              sequence: 4,
              opens_new_tab: false,
              children: [],
            },
            {
              id: "gallery",
              parent: null,
              menu_area: "main",
              label: "Gallery",
              label_i18n: {},
              url: `/${tenantSlug}/gallery`,
              link_type: "internal",
              icon_key: "",
              audience: "public",
              module_dependency: "",
              permission_visibility: "",
              sequence: 5,
              opens_new_tab: false,
              children: [],
            },
            {
              id: "contact",
              parent: null,
              menu_area: "main",
              label: "Contact",
              label_i18n: {},
              url: "#contact",
              link_type: "anchor",
              icon_key: "",
              audience: "public",
              module_dependency: "",
              permission_visibility: "",
              sequence: 6,
              opens_new_tab: false,
              children: [],
            },
          ];

    return (
      <>
        <PublicSkipLink />
        <main
          id="main-content"
          tabIndex={-1}
          className="min-h-screen bg-slate-50"
          style={{ fontFamily: theme.font_family }}
        >
          <PublicSiteHeader
            tenantSlug={tenantSlug}
            institutionName={data.contact.institution.name}
            siteTitle={data.homepage.website.site_title}
            theme={theme}
            navigation={navigation}
            searchEnabled={Boolean(data.siteConfig.settings.search_enabled)}
            adminLoginEnabled
          />

          <TopNoticeStrip data={data} tenantSlug={tenantSlug} theme={theme} />

          <HeroSection
            section={heroSection}
            data={data}
            theme={theme}
            tenantSlug={tenantSlug}
          />

          {data.homepage.sections.map((section) => (
            <RenderHomepageSection
              key={section.id ?? section.section_key}
              section={section}
              data={data}
              tenantSlug={tenantSlug}
              theme={theme}
            />
          ))}

          <section id="contact" className="mx-auto max-w-7xl px-4 sm:px-6 py-6">
            <div className="grid gap-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm lg:grid-cols-[0.85fr_1.15fr]">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.25em] text-slate-400">
                  Contact
                </p>
                <h2 className="mt-1 text-2xl font-bold text-slate-950">
                  Reach the institution
                </h2>
                <div className="mt-4 space-y-2 text-sm text-slate-700">
                  <p>
                    <span className="font-medium text-slate-950">Email:</span>{" "}
                    {data.contact.institution.email || "Not published"}
                  </p>
                  <p>
                    <span className="font-medium text-slate-950">Phone:</span>{" "}
                    {data.contact.institution.phone || "Not published"}
                  </p>
                  <p>
                    <span className="font-medium text-slate-950">Address:</span>{" "}
                    {data.contact.institution.address || "Not published"}
                  </p>
                </div>
              </div>
              <div className="grid gap-3 md:grid-cols-2">
                {data.contact.directory.slice(0, 4).map((entry) => (
                  <div
                    key={`${entry.name}-${entry.email}`}
                    className="rounded-2xl border border-slate-200 p-4"
                  >
                    <p className="font-medium text-slate-900">{entry.name}</p>
                    <p className="text-sm text-slate-500">
                      {entry.designation}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">
                      {entry.email || entry.phone}
                    </p>
                  </div>
                ))}
                {!data.contact.directory.length ? (
                  <p className="text-sm text-slate-500">
                    Directory not published yet.
                  </p>
                ) : null}
              </div>
            </div>
          </section>

          {footerColumns.length ? (
            <footer className="mt-8 border-t border-slate-200 bg-slate-950 text-slate-200">
              <div className="mx-auto grid max-w-7xl gap-6 px-4 sm:px-6 py-8 md:grid-cols-3">
                {footerColumns.map((column) => (
                  <div key={column.title}>
                    <h2 className="font-semibold text-white">{column.title}</h2>
                    <div className="mt-3 flex flex-col gap-2 text-sm">
                      {column.links.map((link) => (
                        <div key={link.id ?? `${link.label}-${link.url}`}>
                          {renderLink(
                            link.label,
                            link.url,
                            "hover:text-white",
                            tenantSlug,
                            link.opens_new_tab,
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </footer>
          ) : null}
        </main>
      </>
    );
  } catch {
    notFound();
  }
}
