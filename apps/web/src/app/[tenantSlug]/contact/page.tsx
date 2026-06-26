import Link from "next/link";
import { PublicEmptyState, PublicSkipLink } from "../../../components/public-site/PublicAccessibility";
import {
  PublicInnerHero,
  PublicResultHeading,
  publicInputClass,
  publicPrimaryButtonClass,
} from "../../../components/public-site/PublicPageShell";
import { PublicSiteHeader } from "../../../components/public-site/PublicSiteHeader";
import { fetchPublicContact, fetchPublicSiteConfig, PUBLIC_PAGE_REVALIDATE_SECONDS } from "../../../lib/public-site";
import { buildPublicListingMetadata, publicRobotsForConfig } from "../../../lib/public-metadata";

export const revalidate = 120;

interface PageProps {
  params: Promise<{ tenantSlug: string }>;
  searchParams: Promise<{ q?: string; office?: string }>;
}

function normalize(value: string | undefined | null): string {
  return (value ?? "").trim().toLowerCase();
}

function formatAddress(institution: {
  address: string;
  city: string;
  state: string;
  country?: string;
}): string {
  return [institution.address, institution.city, institution.state, institution.country]
    .filter((value) => Boolean(value && value.trim()))
    .join(", ");
}

function contactHref(kind: "email" | "phone", value: string): string {
  if (!value) return "#";
  return kind === "email" ? `mailto:${value}` : `tel:${value.replace(/\s+/g, "")}`;
}

export async function generateMetadata({ params }: PageProps) {
  const { tenantSlug } = await params;
  try {
    const siteConfig = await fetchPublicSiteConfig(tenantSlug);
    return buildPublicListingMetadata(
      tenantSlug,
      "contact",
      "Contact",
      "Official contact information, address, helpline details and public directory for the institution.",
      siteConfig.public_urls?.canonical_base_url,
      publicRobotsForConfig(siteConfig),
    );
  } catch {
    return buildPublicListingMetadata(tenantSlug, "contact", "Contact", "Official contact information and public directory.");
  }
}

export default async function PublicContactPage({ params, searchParams }: PageProps) {
  const { tenantSlug } = await params;
  const { q, office } = await searchParams;
  const [siteConfig, contact] = await Promise.all([
    fetchPublicSiteConfig(tenantSlug),
    fetchPublicContact(tenantSlug),
  ]);
  const query = normalize(q);
  const offices = Array.from(new Set(contact.directory.map((entry) => entry.department).filter(Boolean))).sort();
  const filteredDirectory = contact.directory.filter((entry) => {
    const matchesQuery = !query || [entry.name, entry.designation, entry.department, entry.email, entry.phone]
      .join(" ")
      .toLowerCase()
      .includes(query);
    const matchesOffice = !office || entry.department === office;
    return matchesQuery && matchesOffice;
  });
  const address = formatAddress(contact.institution);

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
          eyebrow="Public helpdesk"
          title="Contact the institution"
          description="Official email, phone, postal address, office directory and public-facing contact points for visitors, applicants, students and stakeholders."
          stats={[
            { label: "Directory entries", value: contact.directory.length },
            { label: "Offices", value: offices.length },
          ]}
        >
          <form action={`/${tenantSlug}/contact`}>
            <label className="text-xs font-bold uppercase tracking-wide text-slate-500" htmlFor="contact-search">Find a contact</label>
            <div className="mt-2 grid gap-2 sm:grid-cols-[1fr_auto]">
              <input id="contact-search" name="q" defaultValue={q ?? ""} placeholder="Search name, office, email or phone" className={publicInputClass} />
              <button className={publicPrimaryButtonClass} type="submit">Search</button>
            </div>
            {offices.length ? (
              <select name="office" aria-label="Filter by office" defaultValue={office ?? ""} className={`${publicInputClass} mt-2 w-full`}>
                <option value="">All offices</option>
                {offices.map((officeName) => <option key={officeName} value={officeName}>{officeName}</option>)}
              </select>
            ) : null}
          </form>
        </PublicInnerHero>

        <section className="mx-auto grid max-w-7xl gap-6 px-4 sm:px-6 py-8 lg:grid-cols-[0.85fr_1.15fr]">
          <aside className="h-max rounded-3xl border border-slate-200 bg-white p-6 shadow-sm lg:sticky lg:top-36">
            <p className="text-xs font-semibold uppercase tracking-[0.25em] text-slate-400">Official contact</p>
            <h2 className="mt-2 text-2xl font-bold text-slate-950">{contact.institution.name}</h2>
            <div className="mt-5 grid gap-3">
              {contact.institution.email ? (
                <a className="block min-w-0 rounded-2xl border border-slate-200 bg-slate-50 p-4 hover:border-blue-300 hover:bg-white" href={contactHref("email", contact.institution.email)}>
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Email</p>
                  <p className="mt-1 overflow-wrap-anywhere font-semibold text-slate-950">{contact.institution.email}</p>
                </a>
              ) : null}
              {contact.institution.phone ? (
                <a className="block min-w-0 rounded-2xl border border-slate-200 bg-slate-50 p-4 hover:border-blue-300 hover:bg-white" href={contactHref("phone", contact.institution.phone)}>
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Phone</p>
                  <p className="mt-1 overflow-wrap-anywhere font-semibold text-slate-950">{contact.institution.phone}</p>
                </a>
              ) : null}
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Address</p>
                <p className="mt-1 leading-7 text-slate-800">{address || "Address not published yet."}</p>
              </div>
            </div>
            <div className="mt-5 flex flex-wrap gap-3">
              <Link className="inline-flex min-h-11 items-center rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700" href={`/${tenantSlug}/notices?notice_type=admission`}>
                Admission notices
              </Link>
              <Link className="inline-flex min-h-11 items-center rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-500 hover:text-blue-700" href={`/${tenantSlug}/disclosures`}>
                UGC disclosures
              </Link>
            </div>
          </aside>

          <section>
            <PublicResultHeading
              title="Public contact directory"
              description="Use this list for office-level contact points. Personal details should be published only when the institution has authorised them."
              countLabel={`${filteredDirectory.length} result${filteredDirectory.length === 1 ? "" : "s"}`}
            />

            {!filteredDirectory.length ? (
              <PublicEmptyState title="No contact directory entries available" description="The official institution contact details are shown above. Office-level contacts have not been published for the selected search/filter." />
            ) : (
              <div className="grid gap-4 md:grid-cols-2">
                {filteredDirectory.map((entry, index) => (
                  <article key={`${entry.name}-${entry.email}-${index}`} className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md">
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">{entry.department || "Institution office"}</p>
                    <h3 className="mt-2 text-lg font-bold text-slate-950">{entry.name}</h3>
                    {entry.designation ? <p className="mt-1 text-sm text-slate-600">{entry.designation}</p> : null}
                    <div className="mt-4 space-y-2 text-sm">
                      {entry.email ? <a className="block overflow-wrap-anywhere font-semibold text-blue-700 underline-offset-4 hover:underline" href={contactHref("email", entry.email)}>{entry.email}</a> : null}
                      {entry.phone ? <a className="block overflow-wrap-anywhere font-semibold text-slate-700 hover:text-blue-700" href={contactHref("phone", entry.phone)}>{entry.phone}</a> : null}
                      {!entry.email && !entry.phone ? <p className="text-slate-500">No direct contact detail published.</p> : null}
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

