# SQLite website overview lock fix

This patch fixes a second local-only SQLite lock case discovered after login started working.

Root cause:
- The website-builder dashboard called `GET /api/v1/website/overview/`.
- That read endpoint called `ensure_system_presets()` and `ensure_page_type_catalog()`.
- `ensure_system_presets()` uses `update_or_create()` against `WebsiteTemplatePreset`.
- Concurrent local dashboard API calls can collide under SQLite and raise `OperationalError: database is locked`.

Fix:
- `GET /api/v1/website/overview/` is now read-only and no longer seeds global presets or page-type catalogs.
- `GET /api/v1/website/presets/`, `GET /api/v1/website/presets/<key>/`, `GET /api/v1/website/page-types/`, and `GET /api/v1/website/page-template-fields/` no longer seed data during read.
- Preset preview can now use in-code default preset definitions as a read-only fallback if system preset rows have not yet been seeded.
- Existing explicit write/setup paths still seed where needed, including preset application and setup-wizard apply.

Local instructions:
1. Apply this patch over the latest source.
2. Restart the Django and Next.js dev servers.
3. Run `seed_demo_local` if your local database is fresh.

Recommended local commands:

```powershell
cd D:\SaaS_Website\apps\api
.\.venv\Scripts\activate
python manage.py migrate --settings=config.settings.local_sqlite
python manage.py seed_demo_local --settings=config.settings.local_sqlite
python manage.py runserver 127.0.0.1:8000 --settings=config.settings.local_sqlite
```

Then in another terminal:

```powershell
cd D:\SaaS_Website\apps\web
npm run dev -- -p 3001
```

Validation performed:
- Django system check: PASS
- Migration dry-run: PASS
- Local QA read-only tests: PASS
- Website config tests: PASS
- P4 import/export checks: PASS
