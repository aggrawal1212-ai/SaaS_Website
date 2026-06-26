import Link from "next/link";
import { PublicEmptyState, PublicSkipLink } from "../../../components/public-site/PublicAccessibility";
import { PublicInnerHero } from "../../../components/public-site/PublicPageShell";
import { PublicSiteHeader } from "../../../components/public-site/PublicSiteHeader";
import { PublicOptimizedImage, PUBLIC_IMAGE_SIZE_HINTS } from "../../../components/public-site/PublicOptimizedImage";
import { fetchPublicGallery, fetchPublicSiteConfig, PUBLIC_PAGE_REVALIDATE_SECONDS } from "../../../lib/public-site";
import { buildPublicListingMetadata, publicRobotsForConfig } from "../../../lib/public-metadata";

export const revalidate = 120;

interface GalleryPageProps {
  params: Promise<{ tenantSlug: string }>;
}

export async function generateMetadata({ params }: GalleryPageProps) {
  const { tenantSlug } = await params;
  try {
    const siteConfig = await fetchPublicSiteConfig(tenantSlug);
    return buildPublicListingMetadata(
      tenantSlug,
      "gallery",
      "Gallery",
      "Public picture gallery for the institution.",
      siteConfig.public_urls?.canonical_base_url,
      publicRobotsForConfig(siteConfig),
    );
  } catch {
    return buildPublicListingMetadata(tenantSlug, "gallery", "Gallery", "Public picture gallery for the institution.");
  }
}

export default async function PublicGalleryPage({ params }: GalleryPageProps) {
  const { tenantSlug } = await params;

  try {
    const [siteConfig, albums] = await Promise.all([
      fetchPublicSiteConfig(tenantSlug),
      fetchPublicGallery(tenantSlug),
    ]);
    const theme = siteConfig.theme;
    const imageTotal = albums.reduce((total, album) => total + album.images.length, 0);

    return (
      <>
        <PublicSkipLink />
        <main id="main-content" tabIndex={-1} className="min-h-screen bg-slate-50" style={{ fontFamily: theme.font_family }}>
        <PublicSiteHeader
          tenantSlug={tenantSlug}
          institutionName={siteConfig.tenant.name}
          siteTitle={siteConfig.website.site_title}
          theme={theme}
          navigation={siteConfig.navigation}
          searchEnabled={siteConfig.settings.search_enabled}
        />
        <PublicInnerHero
          tenantSlug={tenantSlug}
          theme={theme}
          eyebrow="Picture gallery"
          title={siteConfig.tenant.name}
          description="Published albums and public images uploaded by the institution."
          backLabel="Public home"
          stats={[
            { label: "Albums", value: albums.length },
            { label: "Images", value: imageTotal },
          ]}
        />

        <section className="mx-auto max-w-7xl px-4 sm:px-6 py-8">
          {albums.length ? (
            <div className="space-y-8">
              {albums.map((album) => (
                <article key={album.id} id={album.slug} className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
                  <div className="flex flex-col gap-2 md:flex-row md:items-start md:justify-between">
                    <div>
                      <h2 className="text-2xl font-semibold text-slate-950">{album.title}</h2>
                      {album.description ? <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-600">{album.description}</p> : null}
                    </div>
                    <span className="rounded-full px-3 py-1 text-xs font-semibold uppercase tracking-wide" style={{ backgroundColor: `${theme.primary_color}15`, color: theme.primary_color }}>
                      {album.image_count} images
                    </span>
                  </div>

                  {album.images.length ? (
                    <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
                      {album.images.map((image) => (
                        <figure key={image.id} className="overflow-hidden rounded-2xl border border-slate-200 bg-slate-50">
                          <PublicOptimizedImage
                            src={image.url}
                            alt={image.alt_text || image.caption || album.title}
                            className="h-56 w-full object-cover"
                            width={640}
                            height={360}
                            sizes={PUBLIC_IMAGE_SIZE_HINTS.galleryCard}
                          />
                          <figcaption className="border-t border-slate-200 bg-white px-4 py-3 text-sm text-slate-700">
                            {image.caption || image.file_name || "Gallery image"}
                            {image.alt_text_missing ? <span className="sr-only"> Image description is using the album title because a specific caption was not provided.</span> : null}
                          </figcaption>
                        </figure>
                      ))}
                    </div>
                  ) : (
                    <PublicEmptyState
                      title="No public images in this album"
                      description="This album is published but does not currently contain public images."
                    />
                  )}
                </article>
              ))}
            </div>
          ) : (
            <PublicEmptyState
              title="No public gallery albums yet"
              description="The institution has not published any gallery albums."
            />
          )}
        </section>
        </main>
      </>
    );
  } catch {
    return (
      <>
        <PublicSkipLink />
        <main id="main-content" tabIndex={-1} className="mx-auto max-w-3xl px-4 py-20">
        <div className="rounded-3xl border border-amber-200 bg-amber-50 p-8 text-amber-900">
          <p className="text-sm font-semibold uppercase tracking-wide">Gallery unavailable</p>
          <h1 className="mt-2 text-2xl font-bold">Could not load tenant gallery: {tenantSlug}</h1>
          <p className="mt-3 leading-7">The gallery is not available right now. Please retry after some time or contact the institution office.</p>
          <Link className="mt-5 inline-block rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white" href={`/${tenantSlug}`}>
            Back to public site
          </Link>
        </div>
        </main>
      </>
    );
  }
}

