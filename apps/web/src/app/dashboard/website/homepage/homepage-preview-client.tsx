"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import { ApiError } from "../../../../lib/api-client";
import {
  fetchWebsiteHomepagePreview,
  type WebsiteHomepageSection,
  type WebsiteHomepageVisualPreview,
  type WebsiteNavigationTreeItem,
} from "../../../../lib/website-admin";

function stringValue(value: unknown, fallback = ""): string {
  return typeof value === "string" && value.trim() ? value : fallback;
}

function previewAssetUrl(pathOrUrl: string): string {
  if (!pathOrUrl) return "";
  if (pathOrUrl.startsWith("http://") || pathOrUrl.startsWith("https://")) return pathOrUrl;
  const apiBase = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  return `${apiBase}${pathOrUrl.startsWith("/") ? pathOrUrl : `/${pathOrUrl}`}`;
}

function sectionItems(section: WebsiteHomepageSection): Array<Record<string, unknown>> {
  const rendered = section.rendered_content?.items;
  if (Array.isArray(rendered)) return rendered;
  const contentItems = section.content?.items;
  if (Array.isArray(contentItems)) return contentItems.filter((item): item is Record<string, unknown> => typeof item === "object" && item !== null && !Array.isArray(item));
  const slides = section.content?.slides;
  if (Array.isArray(slides)) return slides.filter((item): item is Record<string, unknown> => typeof item === "object" && item !== null && !Array.isArray(item));
  const stats = section.content?.stats;
  if (Array.isArray(stats)) return stats.filter((item): item is Record<string, unknown> => typeof item === "object" && item !== null && !Array.isArray(item));
  return [];
}

function hrefFor(item: Record<string, unknown>, fallback: string): string {
  return stringValue(item.url, stringValue(item.public_url, fallback));
}

function SmartLink({ href, className, children, opensNewTab = false }: { href: string; className: string; children: ReactNode; opensNewTab?: boolean }) {
  if (!href) return <span className={className}>{children}</span>;
  if (href.startsWith("http://") || href.startsWith("https://")) {
    return <a className={className} href={href} target={opensNewTab ? "_blank" : undefined} rel={opensNewTab ? "noreferrer" : undefined}>{children}</a>;
  }
  return <Link className={className} href={href}>{children}</Link>;
}

function SectionShell({ section, children }: { section: WebsiteHomepageSection; children: ReactNode }) {
  return (
    <section className="px-4 py-4 md:px-6">
      <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-slate-400">{section.section_type.replaceAll("_", " ")}</p>
            <h2 className="mt-1 text-xl font-bold text-slate-950">{section.title || section.section_key}</h2>
            {section.subtitle ? <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">{section.subtitle}</p> : null}
          </div>
          {!section.is_active ? <span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-700">Inactive in public site</span> : null}
        </div>
        {children}
      </div>
    </section>
  );
}

function NavigationBar({ navigation }: { navigation: WebsiteNavigationTreeItem[] }) {
  return (
    <nav className="border-t border-white/10">
      <div className="flex flex-wrap gap-4 px-6 py-3 text-sm text-slate-100">
        {navigation.map((item) => (
          <div key={item.id || `${item.label}-${item.url}`} className="group relative">
            <SmartLink href={item.url} className="font-medium hover:text-white" opensNewTab={item.opens_new_tab}>{item.label}</SmartLink>
            {item.children?.length ? (
              <div className="mt-2 flex flex-col gap-2 text-xs text-slate-300 md:absolute md:left-0 md:top-full md:z-20 md:hidden md:min-w-56 md:rounded-2xl md:border md:border-slate-200 md:bg-white md:p-3 md:text-slate-700 md:shadow-xl md:group-hover:flex">
                {item.children.map((child) => <SmartLink key={child.id || `${child.label}-${child.url}`} href={child.url} className="rounded-xl px-3 py-2 hover:bg-slate-100" opensNewTab={child.opens_new_tab}>{child.label}</SmartLink>)}
              </div>
            ) : null}
          </div>
        ))}
        {!navigation.length ? <span className="text-slate-300">No menu links yet.</span> : null}
      </div>
    </nav>
  );
}

function HeroPreview({ section, preview }: { section?: WebsiteHomepageSection; preview: WebsiteHomepageVisualPreview }) {
  const items = section ? sectionItems(section) : [];
  const first = items[0] ?? {};
  const title = stringValue(first.title, section?.title || preview.website.site_title || preview.tenant.name);
  const summary = stringValue(first.summary, section?.subtitle || preview.website.tagline || [preview.contact.institution.city, preview.contact.institution.state].filter(Boolean).join(", ") || "Institution homepage preview");
  return (
    <section className="px-4 py-6 md:px-6">
      <div className="overflow-hidden rounded-[2rem] border border-slate-200 bg-white shadow-sm">
        <div className="grid lg:grid-cols-[1.2fr_0.8fr]">
          <div className="p-8 text-white" style={{ background: `linear-gradient(135deg, ${preview.theme.secondary_color}, ${preview.theme.primary_color})` }}>
            <p className="text-xs font-semibold uppercase tracking-[0.28em]" style={{ color: preview.theme.accent_color }}>Public homepage preview</p>
            <h1 className="mt-4 text-4xl font-bold tracking-tight">{title}</h1>
            <p className="mt-4 max-w-3xl text-sm leading-7 text-slate-100">{summary}</p>
            <div className="mt-6 flex flex-wrap gap-3">
              <SmartLink href={`/${preview.tenant.slug}/disclosures`} className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-blue-50">UGC disclosures</SmartLink>
              <SmartLink href={`/${preview.tenant.slug}/notices`} className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10">Latest notices</SmartLink>
            </div>
          </div>
          <div className="bg-slate-50 p-8">
            {preview.theme.logo_url ? <img src={previewAssetUrl(preview.theme.logo_url)} alt={`${preview.tenant.name} logo`} className="h-24 w-24 rounded-3xl bg-white object-contain p-3 shadow-sm" /> : <div className="flex h-24 w-24 items-center justify-center rounded-3xl bg-white text-2xl font-bold text-slate-400 shadow-sm">Logo</div>}
            <div className="mt-6 grid gap-3">
              <MiniInfo label="Email" value={preview.contact.institution.email || "Not published"} />
              <MiniInfo label="Phone" value={preview.contact.institution.phone || "Not published"} />
              <MiniInfo label="Location" value={[preview.contact.institution.city, preview.contact.institution.state].filter(Boolean).join(", ") || "Not published"} />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

function MiniInfo({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">{label}</p>
      <p className="mt-1 text-sm font-semibold text-slate-900">{value}</p>
    </div>
  );
}

function QuickLinksSection({ section, preview }: { section: WebsiteHomepageSection; preview: WebsiteHomepageVisualPreview }) {
  const manualLinks = sectionItems(section);
  const sourceLinks = preview.quick_link_groups.find((group) => group.area === "homepage")?.links ?? [];
  const links = manualLinks.length ? manualLinks.map((item, index) => ({ id: stringValue(item.id, `manual-${index}`), label: stringValue(item.label, stringValue(item.title, "Quick link")), url: stringValue(item.url, "#"), icon_key: stringValue(item.icon_key, ""), sequence: index, is_active: true })) : sourceLinks;
  return (
    <SectionShell section={section}>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {links.slice(0, 10).map((link) => (
          <SmartLink key={link.id || `${link.label}-${link.url}`} href={link.url} className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm font-semibold text-slate-800 shadow-sm transition hover:-translate-y-0.5 hover:border-blue-300 hover:bg-white hover:text-blue-700 hover:shadow-md">
            {link.label}
          </SmartLink>
        ))}
        {!links.length ? <p className="text-sm text-slate-500">No quick links are configured yet.</p> : null}
      </div>
    </SectionShell>
  );
}

function NoticeSection({ section, tenantSlug }: { section: WebsiteHomepageSection; tenantSlug: string }) {
  const items = sectionItems(section);
  return (
    <SectionShell section={section}>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {items.slice(0, 9).map((item, index) => (
          <SmartLink key={`${stringValue(item.title, "notice")}-${index}`} href={hrefFor(item, `/${tenantSlug}/notices`)} className="rounded-2xl border border-slate-200 p-4 transition hover:-translate-y-0.5 hover:shadow-md">
            <p className="text-sm font-semibold text-slate-950">{stringValue(item.title, "Notice")}</p>
            <p className="mt-2 line-clamp-3 text-sm leading-6 text-slate-600">{stringValue(item.summary, "Open notices for details.")}</p>
          </SmartLink>
        ))}
        {!items.length ? <p className="text-sm text-slate-500">No published notices for this source yet.</p> : null}
      </div>
    </SectionShell>
  );
}

function CardGridSection({ section, tenantSlug }: { section: WebsiteHomepageSection; tenantSlug: string }) {
  const items = sectionItems(section);
  const html = section.section_type === "custom_html_limited" ? stringValue(section.content?.html, "") : "";
  return (
    <SectionShell section={section}>
      {html ? <div className="prose max-w-none" dangerouslySetInnerHTML={{ __html: html }} /> : null}
      {items.length ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {items.slice(0, 9).map((item, index) => {
            const label = stringValue(item.label, stringValue(item.title, "Item"));
            const url = hrefFor(item, `/${tenantSlug}`);
            return (
              <SmartLink key={`${label}-${index}`} href={url} className="rounded-2xl border border-slate-200 bg-slate-50 p-4 hover:bg-white hover:shadow-sm">
                {stringValue(item.value, "") ? <p className="text-2xl font-bold text-slate-950">{stringValue(item.value)}</p> : null}
                <p className="text-sm font-semibold text-slate-900">{label}</p>
                {stringValue(item.summary, "") ? <p className="mt-2 text-sm leading-6 text-slate-500">{stringValue(item.summary)}</p> : null}
              </SmartLink>
            );
          })}
        </div>
      ) : !html ? <p className="text-sm text-slate-500">This section has no preview content yet.</p> : null}
    </SectionShell>
  );
}

function GallerySection({ section }: { section: WebsiteHomepageSection }) {
  const items = sectionItems(section);
  return (
    <SectionShell section={section}>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {items.slice(0, 8).map((item, index) => {
          const imageUrl = stringValue(item.image_url, stringValue(item.url, ""));
          return (
            <figure key={`${stringValue(item.title, stringValue(item.caption, "gallery"))}-${index}`} className="overflow-hidden rounded-2xl border border-slate-200 bg-slate-50">
              {imageUrl ? <img src={previewAssetUrl(imageUrl)} alt={stringValue(item.caption, "Gallery image")} className="h-36 w-full object-cover" /> : <div className="flex h-36 items-center justify-center bg-slate-200 text-sm text-slate-500">Image</div>}
              <figcaption className="p-3 text-sm font-medium text-slate-800">{stringValue(item.caption, stringValue(item.title, "Gallery"))}</figcaption>
            </figure>
          );
        })}
        {!items.length ? <p className="text-sm text-slate-500">No gallery items to preview.</p> : null}
      </div>
    </SectionShell>
  );
}

function RenderSection({ section, preview }: { section: WebsiteHomepageSection; preview: WebsiteHomepageVisualPreview }) {
  if (section.section_type === "hero_slider") return null;
  if (section.section_type === "quick_links") return <QuickLinksSection section={section} preview={preview} />;
  if (section.section_type === "notice_ticker" || section.source_type === "notices") return <NoticeSection section={section} tenantSlug={preview.tenant.slug} />;
  if (section.section_type === "gallery_strip" || section.source_type === "gallery") return <GallerySection section={section} />;
  return <CardGridSection section={section} tenantSlug={preview.tenant.slug} />;
}

function HomepageVisualFrame({ preview }: { preview: WebsiteHomepageVisualPreview }) {
  const sections = [...preview.sections].sort((a, b) => a.sequence - b.sequence);
  const hero = sections.find((section) => section.section_type === "hero_slider") ?? sections[0];
  const visibleSections = sections.filter((section) => section.section_type !== "hero_slider");
  return (
    <div className="overflow-hidden rounded-[2rem] border border-slate-300 bg-slate-50 shadow-sm" style={{ fontFamily: preview.theme.font_family }}>
      <header className="text-white" style={{ backgroundColor: preview.theme.secondary_color }}>
        <div className="flex flex-col gap-4 px-6 py-5 md:flex-row md:items-center md:justify-between">
          <div className="flex items-center gap-4">
            {preview.theme.logo_url ? <img src={previewAssetUrl(preview.theme.logo_url)} alt={`${preview.tenant.name} logo`} className="h-14 w-14 rounded-2xl bg-white object-contain p-2" /> : null}
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide" style={{ color: preview.theme.accent_color }}>Institutional public portal</p>
              <h1 className="text-xl font-bold tracking-tight">{preview.website.site_title || preview.tenant.name}</h1>
            </div>
          </div>
          <div className="flex flex-wrap gap-3">
            <SmartLink href={`/${preview.tenant.slug}/search`} className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-slate-100">Search</SmartLink>
            <SmartLink href="/auth/login" className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10">Admin login</SmartLink>
          </div>
        </div>
        <NavigationBar navigation={preview.navigation} />
      </header>
      <HeroPreview section={hero} preview={preview} />
      {visibleSections.map((section) => <RenderSection key={section.id || section.section_key} section={section} preview={preview} />)}
      <section className="px-4 py-4 md:px-6">
        <div className="grid gap-5 rounded-3xl border border-slate-200 bg-white p-5 shadow-sm lg:grid-cols-[0.9fr_1.1fr]">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.24em] text-slate-400">Contact</p>
            <h2 className="mt-1 text-xl font-bold text-slate-950">Reach the institution</h2>
            <div className="mt-4 space-y-2 text-sm text-slate-700">
              <p><span className="font-medium text-slate-950">Email:</span> {preview.contact.institution.email || "Not published"}</p>
              <p><span className="font-medium text-slate-950">Phone:</span> {preview.contact.institution.phone || "Not published"}</p>
              <p><span className="font-medium text-slate-950">Address:</span> {[preview.contact.institution.address, preview.contact.institution.city, preview.contact.institution.state].filter(Boolean).join(", ") || "Not published"}</p>
            </div>
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            {preview.contact.directory.slice(0, 4).map((entry) => (
              <div key={`${entry.name}-${entry.email}-${entry.phone}`} className="rounded-2xl border border-slate-200 p-4">
                <p className="font-medium text-slate-900">{entry.name}</p>
                <p className="text-sm text-slate-500">{entry.designation}</p>
                <p className="mt-1 text-xs text-slate-500">{entry.email || entry.phone || entry.department}</p>
              </div>
            ))}
            {!preview.contact.directory.length ? <p className="text-sm text-slate-500">Directory not published yet.</p> : null}
          </div>
        </div>
      </section>
      {preview.footer.length ? (
        <footer className="mt-4 border-t border-slate-200 bg-slate-950 text-slate-200">
          <div className="grid gap-6 px-6 py-8 md:grid-cols-3">
            {preview.footer.map((column) => (
              <div key={column.id || column.title}>
                <h2 className="font-semibold text-white">{column.title}</h2>
                <div className="mt-3 flex flex-col gap-2 text-sm">
                  {column.links.map((link) => <SmartLink key={link.id || `${link.label}-${link.url}`} href={link.url} className="hover:text-white" opensNewTab={link.opens_new_tab}>{link.label}</SmartLink>)}
                </div>
              </div>
            ))}
          </div>
        </footer>
      ) : null}
    </div>
  );
}

export function HomepagePreviewClient() {
  const [preview, setPreview] = useState<WebsiteHomepageVisualPreview | null>(null);
  const [includeInactive, setIncludeInactive] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function loadData(nextIncludeInactive = includeInactive) {
    setLoading(true);
    setError(null);
    try {
      const payload = await fetchWebsiteHomepagePreview(nextIncludeInactive);
      setPreview(payload);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load homepage preview.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadData(includeInactive);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [includeInactive]);

  if (loading && !preview) {
    return <main className="mx-auto max-w-5xl px-6 py-8"><div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm"><p className="text-sm text-slate-600">Loading homepage preview...</p></div></main>;
  }

  if (error && !preview) {
    return (
      <main className="mx-auto max-w-5xl px-6 py-8">
        <div className="rounded-3xl border border-red-200 bg-red-50 p-8 text-red-800 shadow-sm">
          <h1 className="text-xl font-semibold">Homepage preview could not load</h1>
          <p className="mt-2 text-sm">{error}</p>
          <button className="mt-5 rounded-xl bg-red-700 px-4 py-2 text-sm font-semibold text-white" onClick={() => void loadData()}>Retry</button>
        </div>
      </main>
    );
  }

  if (!preview) return null;

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
        <div className="bg-gradient-to-r from-slate-950 via-blue-800 to-indigo-700 px-6 py-7 text-white">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <p className="text-sm font-semibold uppercase tracking-wide text-blue-100">Homepage preview</p>
              <h1 className="mt-1 text-3xl font-bold tracking-tight">Public homepage before publishing</h1>
              <p className="mt-2 max-w-3xl text-sm leading-6 text-blue-50">
                Preview the public entry page as a visitor will see it.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <Link href="/dashboard/website/homepage/sections" className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-blue-50">Edit sections</Link>
              <Link href="/dashboard/website" className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10">Edit builder</Link>
              <Link href="/dashboard/website/features" className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10">Choose features</Link>
              <Link href={preview.public_preview_url} className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10">Open live public site</Link>
              <button className="rounded-xl border border-white/30 px-4 py-2 text-sm font-semibold text-white hover:bg-white/10" onClick={() => void loadData()}>Refresh</button>
            </div>
          </div>
        </div>
      </header>

      {error ? <div className="mt-5 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">{error}</div> : null}

      <section className="mt-6 grid gap-6 xl:grid-cols-[0.85fr_1.15fr]">
        <div className="space-y-6">
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-xl font-semibold text-slate-950">Preview controls</h2>
            <label className="mt-4 flex items-start gap-3 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700">
              <input type="checkbox" checked={includeInactive} onChange={(event) => setIncludeInactive(event.target.checked)} className="mt-1" />
              <span><span className="font-semibold text-slate-950">Show draft/inactive homepage sections</span><br />Useful while building. Turn this off to approximate the live public homepage.</span>
            </label>
            {preview.preview_mode?.note ? <p className="mt-3 rounded-2xl bg-blue-50 p-4 text-sm text-blue-800">{preview.preview_mode.note}</p> : null}
          </div>
        </div>

        <div>
          <div className="mb-3 flex items-center justify-between gap-3">
            <div>
              <h2 className="text-xl font-semibold text-slate-950">Visual homepage preview</h2>
              <p className="mt-1 text-sm text-slate-600">This is a dashboard rendering, not a screenshot. Use “Open live public site” for the actual public route.</p>
            </div>
          </div>
          <HomepageVisualFrame preview={preview} />
        </div>
      </section>
    </main>
  );
}

function MetricCard({ label, value, helper }: { label: string; value: string | number; helper: string }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-3 truncate text-2xl font-bold capitalize text-slate-950">{value}</p>
      <p className="mt-1 text-sm text-slate-500">{helper}</p>
    </div>
  );
}
