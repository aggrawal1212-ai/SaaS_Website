# Local Acceptance Checklist — HEI SaaS Website Builder

Use this checklist after applying the latest local-first source ZIP. This is for local functional acceptance only, not deployment or production hardening.

## 1. Start local services

From `D:\SaaS_Website`:

```cmd
docker compose up -d --build db redis
docker compose run --rm api python manage.py migrate
docker compose run --rm api python manage.py seed_platform
docker compose run --rm api python manage.py seed_local_acceptance
docker compose run --rm api python manage.py verify_local_setup
docker compose run --rm api python manage.py verify_local_setup --include-demo
docker compose run --rm api python manage.py smoke_local --fail-fast
docker compose up -d --build api web
docker compose ps
```

Expected ports:

```text
Frontend: http://localhost:3000
API:      http://localhost:8000
Demo:     http://localhost:3000/demo
```

## 2. Platform-superuser flow

1. Open `http://localhost:3000/auth/login`.
2. Login as the platform superuser.
3. Confirm the dashboard shows platform operations only.
4. Open Institution Onboarding.
5. Create a new institution with a unique slug and a master-admin email different from the platform email.
6. Confirm the success payload shows tenant slug, master-admin credentials/handoff information and public URL.

## 3. Institution master-admin flow

1. Logout.
2. Login as the new institution master admin.
3. Confirm `/dashboard` shows the institution dashboard, not platform operations.
4. Open Welcome Checklist.
5. Open Start Website.
6. Run Preview, then Apply.
7. Confirm the success panel shows a public website URL.

## 4. Builder content flow

Create or verify at least one item in each website-builder area:

- Branding/site settings enough to show institution name and logo/colors if available.
- One published public page.
- One published notice.
- One public document.
- One gallery album/image.
- Informational admissions page only.
- Public contact information and contact directory entry.
- Mandatory disclosure list/detail visibility.

Do not test or expand full ERP modules during this acceptance pass.

## 5. Public route smoke

Replace `{tenantSlug}` with the new institution slug and test:

```text
http://localhost:3000/{tenantSlug}
http://localhost:3000/{tenantSlug}/pages
http://localhost:3000/{tenantSlug}/pages/{publishedPageSlug}
http://localhost:3000/{tenantSlug}/admissions
http://localhost:3000/{tenantSlug}/notices
http://localhost:3000/{tenantSlug}/documents
http://localhost:3000/{tenantSlug}/gallery
http://localhost:3000/{tenantSlug}/contact
http://localhost:3000/{tenantSlug}/disclosures
http://localhost:3000/{tenantSlug}/search?q=test
http://localhost:3000/{tenantSlug}/robots.txt
http://localhost:3000/{tenantSlug}/sitemap.xml
```

Expected result: no intended public route should return 400, 401, 403, 404 or 500.

## 6. Navigation hardening check

From the dashboard navigation/footer settings, enter a few common local internal formats and verify the public site keeps them under the current tenant slug:

```text
/pages/about
pages/about
/contact
contact
/admissions
admissions
/notices
notices
/documents
documents
/gallery
gallery
/search
search
```

Expected result: links should open under `/{tenantSlug}/...` where they are known public website routes. External links such as `https://example.edu`, `mailto:office@example.edu` and `tel:+911234567890` should remain unchanged.

## 7. Commands for final checks

```cmd
docker compose run --rm api python manage.py check --settings=config.settings.test
docker compose run --rm api python manage.py makemigrations --check --dry-run --settings=config.settings.test
docker compose run --rm api python manage.py test tests.public_site.test_l5_public_site_smoke --settings=config.settings.test -v 2 --keepdb
docker compose run --rm web npm run typecheck
```

If all checks pass and the manual public route smoke is clean, the local website-builder journey is ready for user review. Production/deployment work should remain paused until this local acceptance is confirmed.

## 8. Browser smoke gate after L5 Part 4

After the API and web containers are running and the demo tenant has been seeded, run the focused public-site browser smoke check from the web container or local `apps/web` folder.

Docker command from `D:\SaaS_Website`:

```cmd
docker compose run --rm web npm run e2e:public-site
```

If Playwright reports that browser binaries are missing, install Chromium once and rerun the smoke:

```cmd
docker compose run --rm web npm run e2e:install
docker compose run --rm web npm run e2e:public-site
```

Equivalent command from `D:\SaaS_Website\apps\web` if you are running Node directly on Windows:

```cmd
npm run e2e:public-site
```

This browser smoke now fails on any intended public route that returns `400`, `401`, `403`, `404` or `500`. It covers the seeded demo homepage, page index, About page, admissions shortcut, notices, documents, gallery, contact, disclosures, search, invalid search filter fallback, `robots.txt`, `sitemap.xml`, and the core public header links.


## 9. Final local browser acceptance after L8 Part 21

After API and web containers are running, execute the final local acceptance chain:

```cmd
docker compose run --rm web npm run audit:local-acceptance
docker compose run --rm web npm run audit:playwright-docker
docker compose run --rm web npm run e2e:local-acceptance
```

This uses the deterministic local accounts created by `seed_local_acceptance`: `platform-admin@example.com / Demo@12345` and `demo-admin@example.com / Demo@12345`.
