# Next Part Context — After P6 Part 8

Date: 2026-06-14  
Project: SaaS Website Builder / HEI compliance engine

## Current completed state

P6 Part 8 added authenticated revision history and evidence timeline support for disclosure items.

Implemented:

- `GET /api/v1/disclosures/items/<id>/timeline/`
- tenant-scoped revision-history payload for each disclosure item
- version rows with status, version number, actor labels, timestamps, change summary, document counts and visibility summary
- evidence timeline rows with document metadata and visibility classification
- private/restricted evidence safety: no private URLs or storage paths are returned
- anonymous public disclosure payloads still expose only public file assets
- P6 audit inventory updated
- tests for version ordering, tenant isolation, permission rejection, private evidence safety, and public private-document exclusion

## Important constraints preserved

- GET/read endpoints remain read-only.
- Timeline access requires `disclosures.view`.
- Direct-ID cross-tenant timeline lookup returns 404.
- Anonymous public disclosure APIs remain restricted to published/Not Applicable rows and public file assets.
- No document lifecycle migration was added.
- No evidence expiry/replacement workflow was added in this part.

## Validated commands

```bash
cd apps/api
python manage.py check --settings=config.settings.test
python manage.py makemigrations --check --dry-run --settings=config.settings.test
python manage.py test tests.production_compliance_engine tests.disclosures tests.compliance_review --settings=config.settings.test -v 1
```

Regression targets also passed individually:

```bash
make production-p5-public-rendering-check
make production-p4-import-check
make production-p2-tenant-hardening-check
make production-p3-auth-check
```

Note: `make production-p6-compliance-check` printed successful P6 test output and the final success message but did not return cleanly in this sandbox. The direct equivalent command passed.

## Next recommended package

P6 Part 9 — Evidence Document Freshness and Replacement Policy.

Recommended scope:

1. Add an evidence policy layer without overbuilding full P7 storage lifecycle.
2. Add dashboard/report fields that classify disclosure evidence as:
   - missing;
   - public;
   - private/restricted;
   - stale/needs review where timestamps allow;
   - replacement recommended.
3. Add authenticated evidence review metadata if compatible with current models, or document why it should move to P7.
4. Do not expose private file URLs publicly.
5. Add tests for evidence policy classification, tenant isolation, private evidence handling, and dashboard payload stability.
6. Update P6 audit inventory and docs.

Do not start full P7 media/document lifecycle unless P6 evidence freshness cannot be represented safely without document lifecycle fields.
