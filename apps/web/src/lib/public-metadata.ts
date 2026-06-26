import type { Metadata } from "next";
import {
  publicAssetUrl,
  type PublicSiteConfig,
  type PublicStructuredPageDetail,
} from "./public-site";

const DEFAULT_PUBLIC_DESCRIPTION =
  "Public website, notices, documents, and statutory disclosure information for the institution.";

function cleanText(value: unknown, fallback = ""): string {
  if (typeof value !== "string") return fallback;
  const normalized = value.replace(/\s+/g, " ").trim();
  return normalized || fallback;
}

function trimDescription(value: string): string {
  const cleaned = cleanText(value, DEFAULT_PUBLIC_DESCRIPTION);
  return cleaned.length > 160 ? `${cleaned.slice(0, 157).trim()}…` : cleaned;
}

function robotsPolicy(value: unknown): Metadata["robots"] {
  const policy = cleanText(value, "index,follow").toLowerCase();
  if (policy.includes("noindex")) {
    return { index: false, follow: !policy.includes("nofollow") };
  }
  return { index: true, follow: !policy.includes("nofollow") };
}

export function publicRobotsForConfig(config: PublicSiteConfig): Metadata["robots"] {
  if (!config.settings.public_site_enabled || config.website.maintenance?.enabled) {
    return { index: false, follow: false };
  }
  return robotsPolicy(config.website.seo?.robots_policy);
}

function siteName(config: PublicSiteConfig): string {
  return cleanText(config.website.site_title, cleanText(config.tenant.name, config.tenant.slug));
}

function canonicalUrl(tenantSlug: string, path = "", canonicalBaseUrl = ""): string {
  const cleanPath = path.replace(/^\/+/, "");
  const cleanBase = cleanText(canonicalBaseUrl).replace(/\/$/, "");
  if (cleanBase) return cleanPath ? `${cleanBase}/${cleanPath}` : cleanBase;
  return cleanPath ? `/${tenantSlug}/${cleanPath}` : `/${tenantSlug}`;
}

function openGraphImages(config: PublicSiteConfig): Array<{ url: string; alt: string }> {
  const logoUrl = cleanText(config.theme.logo_url);
  if (!logoUrl) return [];
  return [{ url: publicAssetUrl(logoUrl), alt: `${siteName(config)} logo` }];
}

export function buildPublicHomeMetadata(tenantSlug: string, config: PublicSiteConfig): Metadata {
  const name = siteName(config);
  const title = cleanText(config.website.seo?.homepage_meta_title, name);
  const description = trimDescription(
    cleanText(config.website.seo?.homepage_meta_description, cleanText(config.website.tagline, DEFAULT_PUBLIC_DESCRIPTION)),
  );
  const canonical = canonicalUrl(tenantSlug, "", config.public_urls?.canonical_base_url);
  return {
    title,
    description,
    robots: publicRobotsForConfig(config),
    alternates: { canonical },
    icons: cleanText(config.theme.favicon_url) ? { icon: publicAssetUrl(config.theme.favicon_url) } : undefined,
    openGraph: {
      title,
      description,
      siteName: name,
      type: "website",
      url: canonical,
      images: openGraphImages(config),
    },
  };
}

export function buildPublicPageMetadata(
  tenantSlug: string,
  detail: PublicStructuredPageDetail,
  config?: PublicSiteConfig,
): Metadata {
  const title = cleanText(detail.page.seo_title, cleanText(detail.page.title, detail.page.slug));
  const description = trimDescription(
    cleanText(detail.page.seo_description, cleanText(detail.page.summary, detail.page.content_body)),
  );
  const canonical = cleanText(detail.page.public_url, canonicalUrl(tenantSlug, `pages/${detail.page.slug}`, config?.public_urls?.canonical_base_url));
  return {
    title,
    description,
    robots: config ? publicRobotsForConfig(config) : undefined,
    alternates: { canonical },
    openGraph: {
      title,
      description,
      type: "article",
      url: canonical,
    },
  };
}

export function buildPublicListingMetadata(
  tenantSlug: string,
  sectionPath: string,
  title: string,
  description: string,
  canonicalBaseUrl = "",
  robots?: Metadata["robots"],
): Metadata {
  const cleanDescription = trimDescription(description);
  const canonical = canonicalUrl(tenantSlug, sectionPath, canonicalBaseUrl);
  return {
    title,
    description: cleanDescription,
    robots,
    alternates: { canonical },
    openGraph: {
      title,
      description: cleanDescription,
      type: "website",
      url: canonical,
    },
  };
}
