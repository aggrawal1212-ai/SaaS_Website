# P5 Part 12 — Public Image Optimization Strategy and P5 Closeout Report

Date: 2026-06-14  
Phase: P5 — Public Website Rendering and Academic Template Completion  
Scope: Final P5 public image optimization strategy and closeout inventory.

## Objective

Complete the bounded P5 public visitor hardening stream by adding a local-first image optimization strategy that improves public image loading behavior without introducing cloud/CDN dependencies or changing media-storage architecture.

This part intentionally does not implement thumbnail generation, AVIF/WebP conversion, virus scanning, signed media URLs, or cloud object storage. Those belong to P7 media/document lifecycle and later deployment phases.

## Implemented Changes

### Shared public image component

Added:

```text
apps/web/src/components/public-site/PublicOptimizedImage.tsx
```

The component centralizes public image behavior for the current local-first stack:

- resolves local/media paths through `publicAssetUrl`;
- supports responsive `sizes` hints;
- uses browser-native `loading` behavior;
- uses `decoding` hints;
- applies `fetchPriority` for above-the-fold images;
- keeps the implementation compatible with arbitrary local/media URLs without requiring Next.js remote image optimizer configuration.

### Homepage image hardening

Updated:

```text
apps/web/src/app/[tenantSlug]/page.tsx
```

Homepage public images now use the shared image component:

- header logo uses priority loading;
- hero image uses priority loading and responsive size hints;
- hero logo fallback uses priority loading;
- homepage gallery-strip images use lazy loading and responsive size hints.

### Gallery image hardening

Updated:

```text
apps/web/src/app/[tenantSlug]/gallery/page.tsx
```

Gallery cards now use the shared image component with gallery-specific size hints while preserving alt-text fallback status from P5 Part 7.

### Structured academic page image hardening

Updated:

```text
apps/web/src/app/[tenantSlug]/pages/[slug]/academic-page-renderers.tsx
```

Structured page renderers now use the shared image component for:

- person cards;
- faculty profile photos;
- authority portraits;
- gallery/media cards;
- generic rendered image blocks.

Document/file links still use `publicAssetUrl` directly and were not changed into image rendering.

### Audit coverage

Updated:

```text
apps/api/apps/public_site/rendering_audit.py
apps/api/tests/production_public_rendering/test_public_rendering_audit.py
```

The public rendering audit now includes a dedicated image optimization section with checks for:

- shared public image component;
- homepage priority image usage;
- gallery lazy image usage;
- structured academic media image usage.

Generated:

```text
docs/production_p5_public_rendering/P5_PART12_IMAGE_OPTIMIZATION_INVENTORY_20260614.md
```

## Current P5 Closeout Status

- Page types in catalogue defaults: 39
- Specialized renderers: 38
- Generic fallback: 1, intentionally for `generic_page`
- Recommended specialized-renderer gaps: 0
- Public route contracts checked: 11
- Missing frontend route files: 0
- Public accessibility checks: 7
- Public accessibility failures: 0
- Public performance/cache/metadata/SEO checks: 5
- Public performance/cache/metadata/SEO failures: 0
- Public responsive layout checks: 7
- Public responsive layout failures: 0
- Public image optimization checks: 4
- Public image optimization failures: 0

## Validation

Passed:

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
```

Passed:

```bash
make production-p5-public-rendering-check
```

Result:

```text
Ran 27 tests — OK
P5 public rendering and search checks passed.
```

Passed:

```bash
make production-p4-import-check
```

Result:

```text
Ran 38 tests — OK
P4 import/export checks passed.
```

Passed:

```bash
make production-p2-tenant-hardening-check
```

Result:

```text
Ran 33 tests — OK
P2 tenant hardening checks passed.
```

Passed:

```bash
make production-p3-auth-check
```

Result:

```text
Ran 71 tests — OK
P3 authentication and RBAC checks passed.
```

Passed:

```bash
cd apps/web
npm ci
npx tsc --noEmit
```

Notes:

- `npm ci` still reports 2 moderate vulnerabilities in the existing dependency tree. I did not run `npm audit fix` because dependency remediation can introduce breaking changes and should be handled as a separate bounded package.
- `npm run build` compiled successfully and reached the TypeScript phase, but the command hit the sandbox timeout before a clean exit. I am not marking full production build as passed.

## Migration Notes

No database migration is required.

## Deliberate Limits

This part does not add:

- generated thumbnails;
- WebP/AVIF conversion;
- CDN integration;
- image dimension validation at upload time;
- cloud object storage;
- signed/private media URLs;
- malware scanning.

Those are part of P7 and P11/P10 production infrastructure/security hardening.

## P5 Closeout Assessment

P5 is now locally complete for the current source-code architecture:

- public route contract hardening is in place;
- specialized academic/statutory/listing renderers are in place;
- public search has filters and pagination;
- accessibility/layout checks are in place;
- cache/metadata/SEO file support is in place;
- broken-link readiness is improved;
- final anonymous visitor smoke coverage is present;
- public image usage is centralized and audited.

The next phase should move to P6 compliance/disclosure workflow hardening rather than adding more public renderer variants.
