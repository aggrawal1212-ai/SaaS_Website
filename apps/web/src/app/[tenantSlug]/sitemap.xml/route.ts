import { fetchPublicSeoFile, PUBLIC_SEO_FILE_REVALIDATE_SECONDS } from "../../../lib/public-seo-files";

export const revalidate = 3600;

interface RouteContext {
  params: Promise<{ tenantSlug: string }>;
}

export async function GET(request: Request, { params }: RouteContext) {
  const { tenantSlug } = await params;
  return fetchPublicSeoFile(tenantSlug, "sitemap.xml", request);
}

