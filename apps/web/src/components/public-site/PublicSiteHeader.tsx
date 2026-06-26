import Link from "next/link";
import {
  PublicOptimizedImage,
  PUBLIC_IMAGE_SIZE_HINTS,
} from "./PublicOptimizedImage";
import type {
  PublicNavigationTreeItem,
  PublicSiteConfig,
} from "../../lib/public-site";
import { normalizePublicHref } from "../../lib/public-routes";

type Theme = PublicSiteConfig["theme"];

interface PublicSiteHeaderProps {
  tenantSlug: string;
  institutionName: string;
  siteTitle: string;
  theme: Theme;
  navigation: PublicNavigationTreeItem[];
  searchEnabled: boolean;
  adminLoginEnabled?: boolean;
}

interface FlatNavigationItem extends PublicNavigationTreeItem {
  sourceParentLabel?: string;
}

interface NavigationGroup {
  key: string;
  title: string;
  items: FlatNavigationItem[];
}

const PRIMARY_LABEL_ORDER = [
  "home",
  "about",
  "academics",
  "admissions",
  "ugc disclosures",
  "ugc disclosure",
  "notices",
  "documents",
  "gallery",
  "contact",
];

const GROUP_DEFINITIONS: Array<{
  key: string;
  title: string;
  patterns: string[];
}> = [
  {
    key: "institution",
    title: "Institution",
    patterns: [
      "about",
      "act",
      "statute",
      "development",
      "constituent",
      "authority",
      "governance",
      "organogram",
      "campus",
      "office",
      "committee",
      "policy",
      "approval",
      "rti",
    ],
  },
  {
    key: "academics",
    title: "Academics",
    patterns: [
      "academic",
      "department",
      "programme",
      "program",
      "syllabus",
      "calendar",
      "timetable",
      "regulation",
      "learning",
      "odl",
      "library",
      "faculty",
      "staff",
      "scholar",
    ],
  },
  {
    key: "students",
    title: "Admissions & Student Services",
    patterns: [
      "admission",
      "prospectus",
      "fee",
      "refund",
      "reservation",
      "international",
      "student",
      "scholarship",
      "alumni",
      "facility",
      "sport",
      "ncc",
      "nss",
      "hostel",
      "placement",
      "health",
      "grievance",
      "anti-ragging",
      "equal opportunity",
    ],
  },
  {
    key: "exams_updates",
    title: "Exams & Updates",
    patterns: [
      "exam",
      "result",
      "form",
      "notice",
      "news",
      "event",
      "recruitment",
      "tender",
      "download",
      "newsletter",
      "alert",
    ],
  },
  {
    key: "quality_research",
    title: "Quality & Research",
    patterns: [
      "research",
      "publication",
      "mou",
      "incubation",
      "iqac",
      "naac",
      "nirf",
      "aishe",
      "account",
      "report",
    ],
  },
  {
    key: "utilities",
    title: "Utilities",
    patterns: [
      "search",
      "sitemap",
      "quick",
      "accessibility",
      "feedback",
      "contact",
    ],
  },
];

function normalizeLabel(label: string): string {
  return label.trim().toLowerCase().replace(/\s+/g, " ");
}

function itemKey(
  item: Pick<PublicNavigationTreeItem, "label" | "url">,
): string {
  return `${normalizeLabel(item.label)}::${item.url}`;
}

function flattenNavigation(
  items: PublicNavigationTreeItem[],
  sourceParentLabel = "",
): FlatNavigationItem[] {
  return items.flatMap((item) => [
    { ...item, sourceParentLabel },
    ...flattenNavigation(item.children ?? [], item.label),
  ]);
}

function fallbackItem(
  tenantSlug: string,
  label: string,
  url: string,
  sequence: number,
): PublicNavigationTreeItem {
  return {
    id: `fallback-${normalizeLabel(label).replaceAll(" ", "-")}`,
    parent: null,
    menu_area: "main",
    label,
    label_i18n: {},
    url,
    link_type: url.startsWith("#") ? "anchor" : "internal",
    icon_key: "",
    audience: "public",
    module_dependency: "",
    permission_visibility: "",
    sequence,
    opens_new_tab: false,
    children: [],
  };
}

function isExternalUrl(url: string): boolean {
  return (
    url.startsWith("http://") ||
    url.startsWith("https://") ||
    url.startsWith("mailto:") ||
    url.startsWith("tel:")
  );
}

function pathWithoutQueryOrHash(url: string): string {
  return url.split("?", 1)[0].split("#", 1)[0].replace(/\/+$/g, "").replace(/^\/+/, "");
}

function routeForEssentialLabel(label: string, tenantSlug: string): string {
  const normalized = normalizeLabel(label);
  if (normalized === "home") return `/${tenantSlug}`;
  if (normalized === "admissions" || normalized === "admission") return `/${tenantSlug}/admissions`;
  if (normalized === "ugc disclosures" || normalized === "ugc disclosure" || normalized === "disclosures") return `/${tenantSlug}/disclosures`;
  if (normalized === "notices" || normalized === "notice") return `/${tenantSlug}/notices`;
  if (normalized === "documents" || normalized === "document") return `/${tenantSlug}/documents`;
  if (normalized === "gallery") return `/${tenantSlug}/gallery`;
  if (normalized === "contact" || normalized === "contact us") return `/${tenantSlug}/contact`;
  if (normalized === "search") return `/${tenantSlug}/search`;
  return "";
}

function publicUrlFor(
  item: PublicNavigationTreeItem,
  tenantSlug: string,
): string {
  if (!item.url) return routeForEssentialLabel(item.label, tenantSlug) || `/${tenantSlug}`;
  const url = item.url.trim();
  if (isExternalUrl(url)) return url;

  const essentialRoute = routeForEssentialLabel(item.label, tenantSlug);
  const normalizedPath = pathWithoutQueryOrHash(url);
  const essentialTail = pathWithoutQueryOrHash(essentialRoute).split("/").pop() ?? "";
  const looksLikeOldEssentialRoute =
    !url.startsWith("#") &&
    essentialRoute &&
    (normalizedPath === pathWithoutQueryOrHash(essentialRoute) ||
      normalizedPath.endsWith(`/${essentialTail}`) ||
      normalizedPath === `pages/${essentialTail}` ||
      normalizedPath.endsWith(`/pages/${essentialTail}`));

  if (url === "#contact" || looksLikeOldEssentialRoute) return essentialRoute;
  return normalizePublicHref(url, tenantSlug);
}

function renderPublicLink(
  item: PublicNavigationTreeItem,
  tenantSlug: string,
  className: string,
) {
  const url = publicUrlFor(item, tenantSlug);
  if (isExternalUrl(url)) {
    return (
      <a
        className={className}
        href={url}
        target={item.opens_new_tab ? "_blank" : undefined}
        rel={item.opens_new_tab ? "noreferrer" : undefined}
      >
        {item.label}
      </a>
    );
  }
  return (
    <Link className={className} href={url}>
      {item.label}
    </Link>
  );
}

function dedupeNavigation(
  items: PublicNavigationTreeItem[],
): PublicNavigationTreeItem[] {
  const seen = new Set<string>();
  const result: PublicNavigationTreeItem[] = [];
  for (const item of items) {
    const key = itemKey(item);
    if (seen.has(key)) continue;
    seen.add(key);
    result.push(item);
  }
  return result.sort(
    (a, b) => a.sequence - b.sequence || a.label.localeCompare(b.label),
  );
}

function essentialNavigation(
  tenantSlug: string,
  navigation: PublicNavigationTreeItem[],
  searchEnabled: boolean,
): PublicNavigationTreeItem[] {
  const rootItems = dedupeNavigation(navigation);
  const byLabel = new Map(
    rootItems.map((item) => [normalizeLabel(item.label), item]),
  );
  const selected: PublicNavigationTreeItem[] = [];

  for (const label of PRIMARY_LABEL_ORDER) {
    const match = byLabel.get(label);
    if (match && !selected.some((item) => itemKey(item) === itemKey(match))) {
      selected.push(match);
    }
  }

  const required = [
    fallbackItem(tenantSlug, "Home", `/${tenantSlug}`, 1),
    fallbackItem(tenantSlug, "Admissions", `/${tenantSlug}/admissions`, 2),
    fallbackItem(
      tenantSlug,
      "UGC Disclosures",
      `/${tenantSlug}/disclosures`,
      3,
    ),
    fallbackItem(tenantSlug, "Notices", `/${tenantSlug}/notices`, 4),
    fallbackItem(tenantSlug, "Documents", `/${tenantSlug}/documents`, 5),
    fallbackItem(tenantSlug, "Gallery", `/${tenantSlug}/gallery`, 6),
    fallbackItem(tenantSlug, "Contact", `/${tenantSlug}/contact`, 7),
  ];
  if (searchEnabled)
    required.push(
      fallbackItem(tenantSlug, "Search", `/${tenantSlug}/search`, 8),
    );

  for (const item of required) {
    const labelMatch = selected.some(
      (existing) =>
        normalizeLabel(existing.label) === normalizeLabel(item.label),
    );
    if (!labelMatch) selected.push(item);
  }

  return selected.slice(0, 8);
}

function groupNavigationItems(
  items: FlatNavigationItem[],
  visible: PublicNavigationTreeItem[],
): NavigationGroup[] {
  const visibleKeys = new Set(visible.map(itemKey));
  const grouped = GROUP_DEFINITIONS.map((definition) => ({
    key: definition.key,
    title: definition.title,
    items: [] as FlatNavigationItem[],
  }));
  const other: NavigationGroup = { key: "more", title: "More", items: [] };
  const seen = new Set<string>();

  for (const item of items) {
    const key = itemKey(item);
    if (visibleKeys.has(key) || seen.has(key)) continue;
    seen.add(key);
    const label = normalizeLabel(
      `${item.sourceParentLabel ?? ""} ${item.label}`,
    );
    const targetGroup = grouped.find((group) =>
      GROUP_DEFINITIONS.find(
        (definition) => definition.key === group.key,
      )?.patterns.some((pattern) => label.includes(pattern)),
    );
    (targetGroup ?? other).items.push(item);
  }

  return [...grouped, other]
    .map((group) => ({ ...group, items: group.items.slice(0, 12) }))
    .filter((group) => group.items.length > 0);
}

function PublicNavigation({
  tenantSlug,
  navigation,
  searchEnabled,
  theme,
}: {
  tenantSlug: string;
  navigation: PublicNavigationTreeItem[];
  searchEnabled: boolean;
  theme: Theme;
}) {
  const visible = essentialNavigation(tenantSlug, navigation, searchEnabled);
  const flattened = flattenNavigation(navigation);
  const groups = groupNavigationItems(flattened, visible);

  return (
    <nav className="border-t border-white/10 overflow-visible" aria-label="Primary navigation">
      <div className="mx-auto max-w-7xl px-4 py-3 sm:px-6 overflow-visible">
        <div className="flex items-center gap-2 overflow-visible">
          <div className="flex items-center gap-2 overflow-x-auto overflow-y-visible pb-1 scrollbar-hide" style={{ scrollbarWidth: 'none', msOverflowStyle: 'none' }}>
          {visible.map((item, index) => (
            <div key={`${item.label}-${item.url}`} className="shrink-0">
              {renderPublicLink(
                item,
                tenantSlug,
                index === 0
                  ? "inline-flex min-h-11 items-center rounded-full bg-white px-3 py-2 text-sm font-semibold text-slate-950 shadow-sm hover:bg-slate-100 focus-visible:ring-2 focus-visible:ring-white/70"
                  : "inline-flex min-h-11 items-center rounded-full px-3 py-2 text-sm font-semibold text-slate-100 transition hover:bg-white/10 hover:text-white focus-visible:ring-2 focus-visible:ring-white/70",
              )}
            </div>
          ))}
          </div>
          {groups.length ? (
            <details className="group relative shrink-0 hidden lg:block">
              <summary className="inline-flex min-h-11 cursor-pointer list-none items-center rounded-full px-3 py-2 text-sm font-semibold text-slate-100 transition hover:bg-white/10 hover:text-white focus-visible:ring-2 focus-visible:ring-white/70">
                More ▾
              </summary>
              <div className="absolute right-0 top-11 z-50 grid w-[min(900px,calc(100vw-3rem))] gap-4 rounded-3xl border border-slate-200 bg-white p-5 text-slate-800 shadow-2xl md:grid-cols-3">
                {groups.map((group) => (
                  <div key={group.key}>
                    <p
                      className="mb-2 text-xs font-bold uppercase tracking-[0.2em]"
                      style={{ color: theme.primary_color }}
                    >
                      {group.title}
                    </p>
                    <div className="grid gap-1">
                      {group.items.map((item) => (
                        <div key={`${group.key}-${item.label}-${item.url}`}>
                          {renderPublicLink(
                            item,
                            tenantSlug,
                            "flex min-h-10 items-center rounded-xl px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 hover:text-slate-950 focus-visible:ring-2 focus-visible:ring-blue-500",
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </details>
          ) : null}
        </div>

        <details className="lg:hidden">
          <summary
            className="flex min-h-12 cursor-pointer list-none items-center justify-between rounded-2xl border border-white/20 px-4 py-3 text-sm font-semibold text-white focus-visible:ring-2 focus-visible:ring-white/70"
            aria-label="Open primary navigation menu"
          >
            <span>Menu</span>
            <span aria-hidden="true">☰</span>
          </summary>
          <div className="mt-3 rounded-3xl bg-white p-4 text-slate-800 shadow-xl">
            <div className="grid gap-2 sm:grid-cols-2">
              {visible.map((item) => (
                <div key={`mobile-${item.label}-${item.url}`}>
                  {renderPublicLink(
                    item,
                    tenantSlug,
                    "flex min-h-11 items-center rounded-xl bg-slate-50 px-3 py-2 text-sm font-semibold hover:bg-slate-100 focus-visible:ring-2 focus-visible:ring-blue-500",
                  )}
                </div>
              ))}
            </div>
            {groups.length ? (
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                {groups.map((group) => (
                  <div key={`mobile-${group.key}`}>
                    <p
                      className="mb-2 text-xs font-bold uppercase tracking-[0.2em]"
                      style={{ color: theme.primary_color }}
                    >
                      {group.title}
                    </p>
                    <div className="grid gap-1">
                      {group.items.slice(0, 8).map((item) => (
                        <div
                          key={`mobile-${group.key}-${item.label}-${item.url}`}
                        >
                          {renderPublicLink(
                            item,
                            tenantSlug,
                            "flex min-h-10 items-center rounded-xl px-3 py-2 text-sm font-medium hover:bg-slate-100 focus-visible:ring-2 focus-visible:ring-blue-500",
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            ) : null}
          </div>
        </details>
      </div>
    </nav>
  );
}

export function PublicSiteHeader({
  tenantSlug,
  institutionName,
  siteTitle,
  theme,
  navigation,
  searchEnabled,
  adminLoginEnabled = true,
}: PublicSiteHeaderProps) {
  const displayTitle = siteTitle || institutionName;
  return (
    <header
      className="sticky top-0 z-40 border-b border-white/10 text-white shadow-xl shadow-slate-950/10"
      style={{
        background: `linear-gradient(135deg, ${theme.secondary_color} 0%, ${theme.primary_color} 100%)`,
      }}
    >
      <div className="border-b border-white/10 bg-black/10">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 py-2 text-xs font-semibold uppercase tracking-[0.12em] text-slate-200 sm:px-6">
          <span style={{ color: theme.accent_color }}>
            Official institutional website
          </span>
          <div className="flex flex-wrap gap-2 normal-case tracking-normal">
            <Link
              className="inline-flex min-h-9 items-center rounded-full bg-white/10 px-3 py-1 hover:bg-white/20 focus-visible:ring-2 focus-visible:ring-white/70"
              href={`/${tenantSlug}/notices`}
            >
              Notices
            </Link>
            <Link
              className="inline-flex min-h-9 items-center rounded-full bg-white/10 px-3 py-1 hover:bg-white/20 focus-visible:ring-2 focus-visible:ring-white/70"
              href={`/${tenantSlug}/disclosures`}
            >
              UGC disclosures
            </Link>
            <Link
              className="inline-flex min-h-9 items-center rounded-full bg-white/10 px-3 py-1 hover:bg-white/20 focus-visible:ring-2 focus-visible:ring-white/70"
              href={`/${tenantSlug}/contact`}
            >
              Contact
            </Link>
          </div>
        </div>
      </div>
      <div className="mx-auto flex max-w-7xl flex-col gap-4 px-4 py-4 sm:px-6 md:flex-row md:items-center md:justify-between">
        <Link
          href={`/${tenantSlug}`}
          className="flex min-w-0 items-center gap-3 rounded-3xl p-1 hover:bg-white/5 focus-visible:ring-2 focus-visible:ring-white/70 sm:gap-4"
        >
          {theme.logo_url ? (
            <PublicOptimizedImage
              src={theme.logo_url}
              alt={`${institutionName} logo`}
              className="h-14 w-14 shrink-0 rounded-2xl bg-white object-contain p-2 shadow-lg sm:h-16 sm:w-16"
              width={64}
              height={64}
              sizes={PUBLIC_IMAGE_SIZE_HINTS.logo}
              priority
            />
          ) : (
            <div
              className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-white text-xl font-black shadow-lg sm:h-16 sm:w-16"
              style={{ color: theme.secondary_color }}
            >
              {displayTitle.slice(0, 1).toUpperCase()}
            </div>
          )}
          <div className="min-w-0">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-300">
              Official website
            </p>
            <h1 className="truncate text-xl font-bold tracking-tight sm:text-2xl">
              {displayTitle}
            </h1>
            {institutionName && institutionName !== displayTitle ? (
              <p className="truncate text-sm text-slate-200">{institutionName}</p>
            ) : null}
          </div>
        </Link>
        <div className="flex w-full flex-wrap gap-3 sm:w-auto">
          {searchEnabled ? (
            <Link
              className="inline-flex min-h-11 flex-1 items-center justify-center rounded-xl bg-white px-4 py-2 text-sm font-semibold text-slate-950 shadow-sm hover:bg-slate-100 focus-visible:ring-2 focus-visible:ring-white/70 sm:flex-none"
              href={`/${tenantSlug}/search`}
            >
              Search
            </Link>
          ) : null}
          {adminLoginEnabled ? (
            <Link
              className="inline-flex min-h-11 flex-1 items-center justify-center rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10 focus-visible:ring-2 focus-visible:ring-white/70 sm:flex-none"
              href="/auth/login"
            >
              Admin login
            </Link>
          ) : null}
        </div>
      </div>
      <PublicNavigation
        tenantSlug={tenantSlug}
        navigation={navigation}
        searchEnabled={searchEnabled}
        theme={theme}
      />
    </header>
  );
}
