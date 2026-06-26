from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.conf import settings

from apps.website_config.services import DEFAULT_PAGE_TYPES


@dataclass(frozen=True)
class PublicRouteExpectation:
    key: str
    api_path: str
    frontend_path: str
    purpose: str


@dataclass(frozen=True)
class PublicAccessibilityExpectation:
    key: str
    frontend_path: str
    required_markers: tuple[str, ...]
    purpose: str


@dataclass(frozen=True)
class PublicPerformanceExpectation:
    key: str
    file_path: str
    required_markers: tuple[str, ...]
    purpose: str


@dataclass(frozen=True)
class PublicResponsiveLayoutExpectation:
    key: str
    frontend_path: str
    required_markers: tuple[str, ...]
    purpose: str


@dataclass(frozen=True)
class PublicImageOptimizationExpectation:
    key: str
    file_path: str
    required_markers: tuple[str, ...]
    purpose: str


SPECIALIZED_RENDERER_KEYS = {
    "authority_profile",
    "department_page",
    "faculty_profile",
    "staff_directory",
    # P5 Part 2 statutory/compliance public renderers.
    "aishe_page",
    "committee_page",
    "disclosure_page",
    "grievance_page",
    "iqac_page",
    "naac_page",
    "nirf_page",
    "rti_page",
    "ugc_public_self_disclosure",
    # P5 Part 3 academic and student-service public renderers.
    "about_institution",
    "academic_calendar_page",
    "admission_page",
    "central_facility_page",
    "examination_page",
    "library_page",
    "program_page",
    "research_page",
    "student_service_page",
    "syllabus_page",
    # P5 Part 5 opportunity, support, and external-engagement public renderers.
    "alumni_page",
    "mou_collaboration_page",
    "recruitment_page",
    "scholarship_page",
    "tender_page",
    # P5 Part 4 utility, listing, and operations public renderers.
    "contact_page",
    "download_page",
    "event_page",
    "faq_page",
    "gallery_page",
    "notice_board_page",
    "ordinance_page",
    "organogram_page",
    "policy_page",
    "timetable_page",
}

# Page types that should eventually have purpose-built public templates rather
# than only the generic structured-field renderer. Generic fallback remains safe
# for local-first operation, but these are P5 template-completion gaps.
SPECIALIZED_RENDERER_REQUIRED_KEYS = {
    "about_institution",
    "admission_page",
    "academic_calendar_page",
    "aishe_page",
    "alumni_page",
    "central_facility_page",
    "committee_page",
    "contact_page",
    "disclosure_page",
    "download_page",
    "event_page",
    "examination_page",
    "faq_page",
    "gallery_page",
    "grievance_page",
    "iqac_page",
    "library_page",
    "mou_collaboration_page",
    "naac_page",
    "nirf_page",
    "notice_board_page",
    "ordinance_page",
    "organogram_page",
    "policy_page",
    "program_page",
    "recruitment_page",
    "research_page",
    "rti_page",
    "scholarship_page",
    "student_service_page",
    "syllabus_page",
    "tender_page",
    "timetable_page",
    "ugc_public_self_disclosure",
}

PUBLIC_ROUTE_EXPECTATIONS: tuple[PublicRouteExpectation, ...] = (
    PublicRouteExpectation("homepage", "/api/v1/public/<tenant>/homepage/", "apps/web/src/app/[tenantSlug]/page.tsx", "Public homepage builder payload"),
    PublicRouteExpectation("site_config", "/api/v1/public/<tenant>/site-config/", "apps/web/src/lib/public-site.ts", "Public site settings, branding, navigation and feature flags"),
    PublicRouteExpectation("pages", "/api/v1/public/<tenant>/pages/", "apps/web/src/app/[tenantSlug]/pages/[slug]/page.tsx", "Published structured page list/detail"),
    PublicRouteExpectation("notices", "/api/v1/public/<tenant>/notices/", "apps/web/src/app/[tenantSlug]/notices/page.tsx", "Published notices and circulars"),
    PublicRouteExpectation("gallery", "/api/v1/public/<tenant>/gallery/", "apps/web/src/app/[tenantSlug]/gallery/page.tsx", "Published gallery albums and public images"),
    PublicRouteExpectation("documents", "/api/v1/public/<tenant>/documents/", "apps/web/src/app/[tenantSlug]/documents/page.tsx", "Public document library"),
    PublicRouteExpectation("disclosures", "/api/v1/public/<tenant>/disclosures/", "apps/web/src/app/[tenantSlug]/disclosures/page.tsx", "UGC public disclosure index"),
    PublicRouteExpectation("contact", "/api/v1/public/<tenant>/contact/", "apps/web/src/app/[tenantSlug]/page.tsx", "Institution contact and public directory data"),
    PublicRouteExpectation("search", "/api/v1/public/<tenant>/search/?q=", "apps/web/src/app/[tenantSlug]/search/page.tsx", "Public search over indexed published content"),
    PublicRouteExpectation("robots_txt", "/api/v1/public/<tenant>/robots.txt", "apps/web/src/app/[tenantSlug]/robots.txt/route.ts", "Tenant-scoped robots policy file"),
    PublicRouteExpectation("sitemap_xml", "/api/v1/public/<tenant>/sitemap.xml", "apps/web/src/app/[tenantSlug]/sitemap.xml/route.ts", "Tenant-scoped XML sitemap for published public routes"),
)


PUBLIC_ACCESSIBILITY_EXPECTATIONS: tuple[PublicAccessibilityExpectation, ...] = (
    PublicAccessibilityExpectation("homepage", "apps/web/src/app/[tenantSlug]/page.tsx", ("PublicSkipLink", "id=\"main-content\"", "<header", "<main"), "Homepage includes skip link, main target, header, and main landmark"),
    PublicAccessibilityExpectation("structured_page", "apps/web/src/app/[tenantSlug]/pages/[slug]/page.tsx", ("PublicSkipLink", "id=\"main-content\"", "<main"), "Structured page detail includes skip link and main target"),
    PublicAccessibilityExpectation("notices", "apps/web/src/app/[tenantSlug]/notices/page.tsx", ("PublicSkipLink", "id=\"main-content\"", "aria-label=\"Notice categories\"", "PublicEmptyState"), "Notice listing has skip link, labelled category navigation, and consistent empty state"),
    PublicAccessibilityExpectation("documents", "apps/web/src/app/[tenantSlug]/documents/page.tsx", ("PublicSkipLink", "id=\"main-content\"", "aria-label=\"Document categories\"", "PublicEmptyState"), "Document library has skip link, labelled category navigation, and consistent empty state"),
    PublicAccessibilityExpectation("disclosures", "apps/web/src/app/[tenantSlug]/disclosures/page.tsx", ("PublicSkipLink", "id=\"main-content\"", "aria-label=\"Disclosure sections\"", "PublicEmptyState"), "Disclosure index has skip link, labelled section navigation, and consistent empty state"),
    PublicAccessibilityExpectation("gallery", "apps/web/src/app/[tenantSlug]/gallery/page.tsx", ("PublicSkipLink", "id=\"main-content\"", "alt_text_missing", "PublicEmptyState"), "Gallery has skip link, main target, alt-text fallback signal, and consistent empty state"),
    PublicAccessibilityExpectation("search", "apps/web/src/app/[tenantSlug]/search/page.tsx", ("PublicSkipLink", "id=\"main-content\"", "htmlFor=\"public-search-query\"", "PublicEmptyState"), "Search page has skip link, labelled search input, and consistent empty state"),
)


PUBLIC_PERFORMANCE_EXPECTATIONS: tuple[PublicPerformanceExpectation, ...] = (
    PublicPerformanceExpectation(
        "backend_public_cache_headers",
        "apps/api/apps/public_site/cache.py",
        ("Cache-Control", "stale-while-revalidate", "ETag"),
        "Anonymous public API responses receive short public cache headers and deterministic weak ETags.",
    ),
    PublicPerformanceExpectation(
        "frontend_public_revalidation",
        "apps/web/src/lib/public-site.ts",
        ("PUBLIC_PAGE_REVALIDATE_SECONDS", "PUBLIC_SEARCH_REVALIDATE_SECONDS", "force-cache"),
        "Public frontend fetches use bounded ISR-style revalidation instead of unconditional no-store fetching.",
    ),
    PublicPerformanceExpectation(
        "frontend_public_metadata",
        "apps/web/src/lib/public-metadata.ts",
        ("buildPublicHomeMetadata", "buildPublicPageMetadata", "buildPublicListingMetadata", "openGraph"),
        "Public pages share canonical title, description, robots, and Open Graph metadata builders.",
    ),
    PublicPerformanceExpectation(
        "frontend_public_seo_files",
        "apps/web/src/lib/public-seo-files.ts",
        ("fetchPublicSeoFile", "robots.txt", "sitemap.xml", "PUBLIC_SEO_FILE_REVALIDATE_SECONDS"),
        "Frontend public route handlers proxy tenant-scoped robots.txt and sitemap.xml with bounded cache headers.",
    ),
    PublicPerformanceExpectation(
        "public_broken_link_readiness",
        "apps/api/apps/website_config/services.py",
        ("issues_by_source", "route_checks", "suggested_fix_path", "cross_tenant_public_link"),
        "Broken-link readiness validates public routes, grouped issues, fix hints, unpublished page references, and cross-tenant link safety without external crawling.",
    ),
)




PUBLIC_IMAGE_OPTIMIZATION_EXPECTATIONS: tuple[PublicImageOptimizationExpectation, ...] = (
    PublicImageOptimizationExpectation(
        "shared_public_image_component",
        "apps/web/src/components/public-site/PublicOptimizedImage.tsx",
        ("PUBLIC_IMAGE_SIZE_HINTS", "loading", "decoding", "fetchPriority", "sizes", "publicAssetUrl"),
        "Public images use one shared local-first image component with browser-native lazy loading, async decoding, fetch priority, and responsive size hints.",
    ),
    PublicImageOptimizationExpectation(
        "homepage_priority_images",
        "apps/web/src/app/[tenantSlug]/page.tsx",
        ("PublicOptimizedImage", "PUBLIC_IMAGE_SIZE_HINTS.hero", "PUBLIC_IMAGE_SIZE_HINTS.logo", "priority"),
        "Homepage hero and logo images are marked as priority assets, while section images use responsive size hints.",
    ),
    PublicImageOptimizationExpectation(
        "gallery_lazy_images",
        "apps/web/src/app/[tenantSlug]/gallery/page.tsx",
        ("PublicOptimizedImage", "PUBLIC_IMAGE_SIZE_HINTS.galleryCard", "alt_text_missing"),
        "Gallery images use the shared optimized image component and retain alt-text fallback signalling.",
    ),
    PublicImageOptimizationExpectation(
        "structured_page_media_images",
        "apps/web/src/app/[tenantSlug]/pages/[slug]/academic-page-renderers.tsx",
        ("PublicOptimizedImage", "PUBLIC_IMAGE_SIZE_HINTS.galleryCard", "sizes=", "publicAssetUrl"),
        "Structured academic pages use optimized image rendering for people, authority portraits, media cards, and rendered image blocks while preserving document links.",
    ),
)

PUBLIC_RESPONSIVE_LAYOUT_EXPECTATIONS: tuple[PublicResponsiveLayoutExpectation, ...] = (
    PublicResponsiveLayoutExpectation(
        "homepage",
        "apps/web/src/app/[tenantSlug]/page.tsx",
        ("min-h-screen", "mx-auto", "max-w-7xl", "px-6", "grid", "flex-wrap", "md:", "lg:"),
        "Homepage uses bounded containers, responsive grids, wrapping navigation/action groups, and desktop breakpoints.",
    ),
    PublicResponsiveLayoutExpectation(
        "structured_page",
        "apps/web/src/app/[tenantSlug]/pages/[slug]/page.tsx",
        ("min-h-screen", "mx-auto", "max-w-5xl", "px-6", "md:text-5xl"),
        "Structured public page detail uses a bounded readable content width and responsive heading scale.",
    ),
    PublicResponsiveLayoutExpectation(
        "notices",
        "apps/web/src/app/[tenantSlug]/notices/page.tsx",
        ("min-h-screen", "grid", "lg:grid-cols", "md:flex-row", "flex-wrap", "max-w-6xl"),
        "Notice listing shifts from a single-column mobile layout to a category/sidebar layout on large screens.",
    ),
    PublicResponsiveLayoutExpectation(
        "documents",
        "apps/web/src/app/[tenantSlug]/documents/page.tsx",
        ("min-h-screen", "grid", "lg:grid-cols", "md:flex-row", "max-w-6xl", "w-max"),
        "Document library uses a responsive category/sidebar layout and keeps action buttons from stretching awkwardly.",
    ),
    PublicResponsiveLayoutExpectation(
        "disclosures",
        "apps/web/src/app/[tenantSlug]/disclosures/page.tsx",
        ("min-h-screen", "grid", "lg:grid-cols", "sm:grid-cols", "max-w-7xl", "lg:sticky"),
        "Disclosure index uses responsive metric cards plus a large-screen sticky section index.",
    ),
    PublicResponsiveLayoutExpectation(
        "gallery",
        "apps/web/src/app/[tenantSlug]/gallery/page.tsx",
        ("min-h-screen", "grid", "sm:grid-cols", "lg:grid-cols", "object-cover", "overflow-hidden"),
        "Gallery uses responsive image grids and object-fit media cards to avoid layout overflow.",
    ),
    PublicResponsiveLayoutExpectation(
        "search",
        "apps/web/src/app/[tenantSlug]/search/page.tsx",
        ("min-h-screen", "flex-col", "sm:flex-row", "md:flex-row", "flex-wrap", "max-w-5xl"),
        "Search page stacks controls on mobile and shifts filters/result headers to wider layouts at larger breakpoints.",
    ),
)

def _project_root() -> Path:
    api_base = Path(settings.BASE_DIR).resolve()
    # settings.BASE_DIR is apps/api in this repository layout.
    return api_base.parent.parent


def _frontend_file_exists(relative_path: str) -> bool:
    return (_project_root() / relative_path).exists()


def page_type_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for row in DEFAULT_PAGE_TYPES:
        key = row["key"]
        has_specialized_renderer = key in SPECIALIZED_RENDERER_KEYS
        specialized_recommended = key in SPECIALIZED_RENDERER_REQUIRED_KEYS
        rows.append(
            {
                "key": key,
                "name": row.get("name", key),
                "field_count": len(row.get("fields", [])),
                "required_field_count": sum(1 for field in row.get("fields", []) if field.get("required")),
                "has_specialized_renderer": has_specialized_renderer,
                "uses_generic_renderer": not has_specialized_renderer,
                "specialized_renderer_recommended": specialized_recommended,
                "gap_severity": "high" if specialized_recommended and not has_specialized_renderer else "none",
            }
        )
    return sorted(rows, key=lambda item: item["key"])


def public_route_rows() -> list[dict[str, Any]]:
    return [
        {
            "key": route.key,
            "api_path": route.api_path,
            "frontend_path": route.frontend_path,
            "frontend_file_present": _frontend_file_exists(route.frontend_path),
            "purpose": route.purpose,
        }
        for route in PUBLIC_ROUTE_EXPECTATIONS
    ]


def public_accessibility_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    root = _project_root()
    for check in PUBLIC_ACCESSIBILITY_EXPECTATIONS:
        path = root / check.frontend_path
        content = path.read_text(encoding="utf-8") if path.exists() else ""
        missing_markers = [marker for marker in check.required_markers if marker not in content]
        rows.append(
            {
                "key": check.key,
                "frontend_path": check.frontend_path,
                "frontend_file_present": path.exists(),
                "required_markers": list(check.required_markers),
                "missing_markers": missing_markers,
                "passes": path.exists() and not missing_markers,
                "purpose": check.purpose,
            }
        )
    return rows


def public_performance_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    root = _project_root()
    for check in PUBLIC_PERFORMANCE_EXPECTATIONS:
        path = root / check.file_path
        content = path.read_text(encoding="utf-8") if path.exists() else ""
        missing_markers = [marker for marker in check.required_markers if marker not in content]
        rows.append(
            {
                "key": check.key,
                "file_path": check.file_path,
                "file_present": path.exists(),
                "required_markers": list(check.required_markers),
                "missing_markers": missing_markers,
                "passes": path.exists() and not missing_markers,
                "purpose": check.purpose,
            }
        )
    return rows




def public_responsive_layout_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    root = _project_root()
    for check in PUBLIC_RESPONSIVE_LAYOUT_EXPECTATIONS:
        path = root / check.frontend_path
        content = path.read_text(encoding="utf-8") if path.exists() else ""
        missing_markers = [marker for marker in check.required_markers if marker not in content]
        rows.append(
            {
                "key": check.key,
                "frontend_path": check.frontend_path,
                "frontend_file_present": path.exists(),
                "required_markers": list(check.required_markers),
                "missing_markers": missing_markers,
                "passes": path.exists() and not missing_markers,
                "purpose": check.purpose,
            }
        )
    return rows


def public_image_optimization_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    root = _project_root()
    for check in PUBLIC_IMAGE_OPTIMIZATION_EXPECTATIONS:
        path = root / check.file_path
        content = path.read_text(encoding="utf-8") if path.exists() else ""
        missing_markers = [marker for marker in check.required_markers if marker not in content]
        rows.append(
            {
                "key": check.key,
                "file_path": check.file_path,
                "file_present": path.exists(),
                "required_markers": list(check.required_markers),
                "missing_markers": missing_markers,
                "passes": path.exists() and not missing_markers,
                "purpose": check.purpose,
            }
        )
    return rows


def build_public_rendering_inventory() -> dict[str, Any]:
    page_types = page_type_rows()
    route_rows = public_route_rows()
    renderer_gaps = [row for row in page_types if row["gap_severity"] != "none"]
    missing_frontend_routes = [row for row in route_rows if not row["frontend_file_present"]]
    accessibility_rows = public_accessibility_rows()
    accessibility_failures = [row for row in accessibility_rows if not row["passes"]]
    performance_rows = public_performance_rows()
    performance_failures = [row for row in performance_rows if not row["passes"]]
    responsive_layout_rows = public_responsive_layout_rows()
    responsive_layout_failures = [row for row in responsive_layout_rows if not row["passes"]]
    image_optimization_rows = public_image_optimization_rows()
    image_optimization_failures = [row for row in image_optimization_rows if not row["passes"]]
    return {
        "phase": "P5",
        "title": "Public website rendering audit and template gap map",
        "summary": {
            "page_type_count": len(page_types),
            "specialized_renderer_count": sum(1 for row in page_types if row["has_specialized_renderer"]),
            "generic_renderer_count": sum(1 for row in page_types if row["uses_generic_renderer"]),
            "specialized_renderer_gap_count": len(renderer_gaps),
            "public_route_count": len(route_rows),
            "missing_frontend_route_count": len(missing_frontend_routes),
            "accessibility_check_count": len(accessibility_rows),
            "accessibility_failure_count": len(accessibility_failures),
            "performance_check_count": len(performance_rows),
            "performance_failure_count": len(performance_failures),
            "responsive_layout_check_count": len(responsive_layout_rows),
            "responsive_layout_failure_count": len(responsive_layout_failures),
            "image_optimization_check_count": len(image_optimization_rows),
            "image_optimization_failure_count": len(image_optimization_failures),
        },
        "public_routes": route_rows,
        "accessibility_checks": accessibility_rows,
        "accessibility_failures": accessibility_failures,
        "performance_checks": performance_rows,
        "performance_failures": performance_failures,
        "responsive_layout_checks": responsive_layout_rows,
        "responsive_layout_failures": responsive_layout_failures,
        "image_optimization_checks": image_optimization_rows,
        "image_optimization_failures": image_optimization_failures,
        "page_types": page_types,
        "renderer_gaps": renderer_gaps,
        "missing_frontend_routes": missing_frontend_routes,
        "notes": [
            "The generic structured renderer is retained as a safe fallback for all page types.",
            "P5 should add specialized templates in small groups, starting with statutory/compliance and high-traffic academic pages.",
            "Public API route tests should remain tenant-scoped and should not create settings/theme/config records during GET requests.",
            "P5 Part 7 adds static frontend accessibility checks for skip links, main landmarks, labelled navigation, labelled search, and empty-state consistency.",
            "P5 Part 8 adds short-lived public API cache headers, deterministic weak ETags, frontend public revalidation constants, and centralized metadata builders.",
            "P5 Part 9 adds tenant-scoped robots.txt and sitemap.xml discovery routes and connects them to launch-readiness checks.",
            "P5 Part 10 upgrades broken-link readiness with grouped source issues, core route checks, fix hints, malformed public-route validation, unpublished page checks, and cross-tenant link safety without external crawling.",
            "P5 Part 11 adds static responsive layout checks for major public visitor pages and final anonymous route smoke coverage.",
            "P5 Part 12 adds a local-first public image optimization component, responsive size hints, lazy loading, priority flags for above-the-fold images, and image optimization audit coverage.",
        ],
    }


def render_markdown_inventory(inventory: dict[str, Any]) -> str:
    summary = inventory["summary"]
    lines = [
        "# P5 Public Rendering Inventory",
        "",
        "## Summary",
        "",
        f"- Page types in catalogue defaults: {summary['page_type_count']}",
        f"- Specialized frontend renderers currently mapped: {summary['specialized_renderer_count']}",
        f"- Page types using generic fallback renderer: {summary['generic_renderer_count']}",
        f"- Recommended specialized-renderer gaps: {summary['specialized_renderer_gap_count']}",
        f"- Public route contracts checked: {summary['public_route_count']}",
        f"- Missing frontend route files: {summary['missing_frontend_route_count']}",
        f"- Public accessibility checks: {summary.get('accessibility_check_count', 0)}",
        f"- Public accessibility failures: {summary.get('accessibility_failure_count', 0)}",
        f"- Public performance/cache/metadata checks: {summary.get('performance_check_count', 0)}",
        f"- Public performance/cache/metadata failures: {summary.get('performance_failure_count', 0)}",
        f"- Public responsive layout checks: {summary.get('responsive_layout_check_count', 0)}",
        f"- Public responsive layout failures: {summary.get('responsive_layout_failure_count', 0)}",
        f"- Public image optimization checks: {summary.get('image_optimization_check_count', 0)}",
        f"- Public image optimization failures: {summary.get('image_optimization_failure_count', 0)}",
        "",
        "## Public Route Contracts",
        "",
        "| Key | API path | Frontend file | Present | Purpose |",
        "|---|---|---|---:|---|",
    ]
    for row in inventory["public_routes"]:
        lines.append(
            f"| {row['key']} | `{row['api_path']}` | `{row['frontend_path']}` | {'yes' if row['frontend_file_present'] else 'no'} | {row['purpose']} |"
        )
    lines.extend(["", "## Accessibility and Layout Checks", "", "| Key | Frontend file | Passes | Missing markers | Purpose |", "|---|---|---:|---|---|"])
    for row in inventory.get("accessibility_checks", []):
        missing = ", ".join(f"`{item}`" for item in row["missing_markers"]) or "—"
        lines.append(
            f"| {row['key']} | `{row['frontend_path']}` | {'yes' if row['passes'] else 'no'} | {missing} | {row['purpose']} |"
        )
    lines.extend(["", "## Performance, Metadata, and Cache Checks", "", "| Key | File | Passes | Missing markers | Purpose |", "|---|---|---:|---|---|"])
    for row in inventory.get("performance_checks", []):
        missing = ", ".join(f"`{item}`" for item in row["missing_markers"]) or "—"
        lines.append(
            f"| {row['key']} | `{row['file_path']}` | {'yes' if row['passes'] else 'no'} | {missing} | {row['purpose']} |"
        )
    lines.extend(["", "## Responsive Layout Checks", "", "| Key | Frontend file | Passes | Missing markers | Purpose |", "|---|---|---:|---|---|"])
    for row in inventory.get("responsive_layout_checks", []):
        missing = ", ".join(f"`{item}`" for item in row["missing_markers"]) or "—"
        lines.append(
            f"| {row['key']} | `{row['frontend_path']}` | {'yes' if row['passes'] else 'no'} | {missing} | {row['purpose']} |"
        )
    lines.extend(["", "## Image Optimization Checks", "", "| Key | File | Passes | Missing markers | Purpose |", "|---|---|---:|---|---|"])
    for row in inventory.get("image_optimization_checks", []):
        missing = ", ".join(f"`{item}`" for item in row["missing_markers"]) or "—"
        lines.append(
            f"| {row['key']} | `{row['file_path']}` | {'yes' if row['passes'] else 'no'} | {missing} | {row['purpose']} |"
        )
    lines.extend(["", "## Page Type Renderer Status", "", "| Page type | Name | Fields | Required | Renderer | Gap |", "|---|---|---:|---:|---|---|"])
    for row in inventory["page_types"]:
        renderer = "specialized" if row["has_specialized_renderer"] else "generic fallback"
        gap = row["gap_severity"]
        lines.append(
            f"| `{row['key']}` | {row['name']} | {row['field_count']} | {row['required_field_count']} | {renderer} | {gap} |"
        )
    lines.extend(["", "## Notes", ""])
    for note in inventory["notes"]:
        lines.append(f"- {note}")
    lines.append("")
    return "\n".join(lines)
