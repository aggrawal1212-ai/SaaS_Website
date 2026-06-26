# L8 rich sample websites

## Purpose

L8 Part 2 makes the sample websites more useful for a real local pilot. The earlier L6 catalog proved that complete sample websites could be generated. This phase improves the depth and realism of those samples.

## Reference approach

The sample content is fictional. It must not copy IIT Delhi, IIT Bombay, Delhi University, Kanpur University, any autonomous college, logos, PDF text, names of officers, images, or proprietary wording.

Those public websites are useful only as information-architecture references. Common patterns reflected in the sample blueprints include:

- academic unit / department pages;
- admissions information pages with external links, dates, brochure and helpdesk;
- notices / announcements;
- research and innovation sections;
- central facilities / laboratories;
- public documents and prospectus areas;
- contact directory;
- mandatory disclosure and quality-assurance sections;
- gallery and events.

## Added institution type

A new `research_institute` type was added for IIT-like and national research-institute demonstrations.

Sample tenant slug:

```text
sample-research-institute
```

Blueprint key:

```text
research_institute_complete_demo
```

## Content depth after L8 Part 2

Each complete blueprint now includes at least:

- 15 public pages;
- 8 notices;
- 12 public document placeholders;
- 3 gallery albums;
- 12 generated image placeholders;
- 8 contact entries;
- 8 disclosure examples;
- richer homepage sections, quick links and footer links.

Research-oriented blueprints also include public pages for research, central facilities, innovation/incubation and collaborations.

## Scope guardrails

Admissions remains informational only. The sample websites do not create applicant accounts, admission processing, merit lists, verification, payments, counselling or any ERP workflow.

The following remain outside the local website-builder pilot unless explicitly developed later:

- Student ERP;
- Faculty ERP;
- LMS;
- Hostel workflow;
- Library transaction management;
- Exam Management;
- Attendance;
- Placement workflow;
- Alumni portal;
- Grievance workflow;
- Inventory;
- Payments;
- full admissions workflow.

## Local validation commands

```cmd
python manage.py list_demo_blueprints --validate
python manage.py prepare_institution_type_sample_sites --apply
python manage.py check_local_pilot_readiness --format markdown --fail-on-blockers
npm run e2e:sample-sites
```


## L8 Part 3 sample completeness audit

Run this after generating sample sites and before sub-admin testing:

```cmd
docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
```

This checks all sample website blueprints feature-by-feature and page-by-page, including page-type schema compatibility and internal public links.
