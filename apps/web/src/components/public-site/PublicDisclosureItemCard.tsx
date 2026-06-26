import Link from "next/link";
import type { PublicDisclosure } from "../../lib/public-site";
import { normalizeExternalLink, publicAssetUrl } from "../../lib/public-site";

function renderStructuredData(data: Record<string, unknown>) {
  const entries = Object.entries(data ?? {}).filter(([, value]) => value !== null && value !== undefined && value !== "");
  if (!entries.length) return null;
  return (
    <dl className="mt-4 grid min-w-0 gap-3 rounded-2xl bg-slate-50 p-4 sm:grid-cols-2">
      {entries.map(([key, value]) => (
        <div key={key}>
          <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">{key.replace(/_/g, " ")}</dt>
          <dd className="mt-1 overflow-wrap-anywhere text-sm text-slate-800">
            {typeof value === "object" ? JSON.stringify(value) : String(value)}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function statusPillClass(status: string) {
  if (status === "not_applicable") return "bg-amber-50 text-amber-800";
  return "bg-emerald-50 text-emerald-700";
}

function freshnessPillClass(severity: string) {
  if (severity === "critical") return "bg-red-50 text-red-700";
  if (severity === "warning") return "bg-amber-50 text-amber-800";
  if (severity === "ok") return "bg-emerald-50 text-emerald-700";
  return "bg-slate-100 text-slate-700";
}

function formatDate(value: string | null) {
  if (!value) return "Not available";
  return new Date(value).toLocaleDateString();
}

export function PublicDisclosureItemCard({
  item,
  showPermalink = true,
}: {
  item: PublicDisclosure;
  showPermalink?: boolean;
}) {
  const permalink = item.public_url || `#${item.anchor_id || item.public_code || item.code}`;
  return (
    <article id={item.anchor_id || item.public_code || item.code} className="scroll-mt-32 rounded-3xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{item.code}</p>
          <h3 className="mt-1 text-xl font-semibold text-slate-950">{item.title}</h3>
          <p className="mt-2 overflow-wrap-anywhere text-xs text-slate-500">
            Public permalink: <Link className="font-medium text-blue-700 underline-offset-4 hover:underline focus-visible:ring-2 focus-visible:ring-blue-500" href={permalink}>{permalink}</Link>
          </p>
        </div>
        <div className="flex flex-wrap gap-2 md:justify-end">
          <span className={`w-max rounded-full px-3 py-1 text-xs font-semibold ${statusPillClass(item.status)}`}>
            {item.status === "not_applicable" ? "Not Applicable" : "Published"}
          </span>
          {item.freshness ? (
            <span className={`w-max rounded-full px-3 py-1 text-xs font-semibold ${freshnessPillClass(item.freshness.severity)}`}>
              {item.freshness.label}
            </span>
          ) : null}
        </div>
      </div>

      {item.status === "not_applicable" ? (
        <p className="mt-4 rounded-2xl bg-amber-50 p-4 text-sm leading-6 text-amber-900">
          {item.not_applicable_reason || "Marked Not Applicable by the institution."}
        </p>
      ) : (
        <>
          {item.content_body && <p className="mt-4 whitespace-pre-line leading-7 text-slate-700">{item.content_body}</p>}
          {renderStructuredData(item.structured_data)}
          {!!item.documents.length && (
            <div className="mt-5">
              <h4 className="text-sm font-semibold text-slate-900">Documents</h4>
              <ul className="mt-2 space-y-2">
                {item.documents.map((document) => (
                  <li key={`${item.code}-${document.filename}`}>
                    <a className="overflow-wrap-anywhere text-sm font-medium text-blue-700 underline-offset-4 hover:underline focus-visible:ring-2 focus-visible:ring-blue-500" href={publicAssetUrl(document.url)} target="_blank" rel="noreferrer">
                      {document.label || document.filename}
                    </a>
                    {document.is_primary && <span className="ml-2 rounded-full bg-blue-50 px-2 py-0.5 text-xs text-blue-700">Primary</span>}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {!!item.external_links.length && (
            <div className="mt-5">
              <h4 className="text-sm font-semibold text-slate-900">External links</h4>
              <ul className="mt-2 space-y-2">
                {item.external_links.map((link, index) => {
                  const normalized = normalizeExternalLink(link);
                  return (
                    <li key={`${item.code}-link-${index}`}>
                      <a className="overflow-wrap-anywhere text-sm font-medium text-blue-700 underline-offset-4 hover:underline focus-visible:ring-2 focus-visible:ring-blue-500" href={normalized.url} target="_blank" rel="noreferrer">
                        {normalized.label || normalized.url}
                      </a>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
        </>
      )}

      <dl className="mt-5 grid min-w-0 gap-3 border-t border-slate-100 pt-4 text-xs text-slate-500 sm:grid-cols-3">
        <div>
          <dt className="font-semibold uppercase tracking-wide">Last public update</dt>
          <dd className="mt-1">{formatDate(item.published_at)}</dd>
        </div>
        <div>
          <dt className="font-semibold uppercase tracking-wide">Last reviewed</dt>
          <dd className="mt-1">{formatDate(item.last_reviewed_at)}</dd>
        </div>
        <div>
          <dt className="font-semibold uppercase tracking-wide">Next review due</dt>
          <dd className="mt-1">{formatDate(item.next_review_due_at)}</dd>
        </div>
      </dl>

      {showPermalink ? (
        <div className="mt-4">
          <Link className="inline-flex min-h-10 items-center text-sm font-semibold text-blue-700 underline-offset-4 hover:underline focus-visible:ring-2 focus-visible:ring-blue-500" href={permalink}>
            Open item permalink
          </Link>
        </div>
      ) : null}
    </article>
  );
}
