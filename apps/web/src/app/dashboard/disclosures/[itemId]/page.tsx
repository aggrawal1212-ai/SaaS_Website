import { RouteScopeGuard } from "../../../../components/RouteScopeGuard";
import { DisclosureDetailClient } from "./disclosure-detail-client";

export const metadata = {
  title: "Disclosure Item | HEI SaaS Platform",
};

interface DisclosureDetailPageProps {
  params: Promise<{ itemId: string }>;
}

export default async function DisclosureDetailPage({ params }: DisclosureDetailPageProps) {
  const { itemId } = await params;
  return (
    <RouteScopeGuard mode="tenant" title="Disclosure detail requires an institution context">
      <DisclosureDetailClient itemId={itemId} />
    </RouteScopeGuard>
  );
}
