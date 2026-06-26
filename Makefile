.PHONY: up down build migrations migrate seed verify-local demo verify-demo local-init superuser test logs shell sqlite-migrate sqlite-demo sqlite-test sqlite-smoke sqlite-qa sqlite-fresh sqlite-report sqlite-final-docs production-p0-audit production-p1-ux-check production-p2-tenant-hardening-check local-repair-db production-p3-auth-check production-p4-import-check production-p5-public-rendering-check production-p6-compliance-check production-p7-media-check production-p7-closeout-check production-p8-launch-check production-p9-observability-check production-p10-billing-check production-p10-security-privacy-check production-p10-security-closeout-check production-p10-final-closeout-check production-p11-onboarding-check production-p11-deployment-check production-p12-release-confidence-check production-p12-browser-e2e-check production-p12-staging-smoke-check production-p12-release-evidence-check local-e2e-smoke local-acceptance local-l6-acceptance local-l7-pilot-readiness local-pilot-walkthrough local-pilot-feedback

up:
	docker compose up -d --build

down:
	docker compose down

build:
	docker compose build

migrations:
	docker compose run --rm api python manage.py makemigrations

migrate:
	docker compose run --rm api python manage.py migrate

seed:
	docker compose run --rm api python manage.py seed_platform

verify-local:
	docker compose run --rm api python manage.py verify_local_setup

demo:
	docker compose run --rm api python manage.py seed_local_acceptance

verify-demo:
	docker compose run --rm api python manage.py verify_local_setup --include-demo

local-init:
	bash infra/scripts/local_setup.sh

superuser:
	docker compose run --rm api python manage.py createsuperuser

test:
	docker compose run --rm api python manage.py test tests --settings=config.settings.test

logs:
	docker compose logs -f api

shell:
	docker compose run --rm api python manage.py shell

# Optional non-Docker local testing path. PostgreSQL/Docker remains the main path.
sqlite-migrate:
	cd apps/api && DJANGO_SETTINGS_MODULE=config.settings.local_sqlite python manage.py migrate --run-syncdb

sqlite-demo:
	cd apps/api && DJANGO_SETTINGS_MODULE=config.settings.local_sqlite python manage.py seed_local_acceptance

sqlite-test:
	cd apps/api && DJANGO_SETTINGS_MODULE=config.settings.test python manage.py test tests

sqlite-smoke:
	bash infra/scripts/local_backend_smoke.sh

sqlite-qa:
	bash infra/scripts/local_full_qa.sh

sqlite-fresh:
	rm -f apps/api/db.sqlite3
	bash infra/scripts/local_backend_smoke.sh

sqlite-report:
	bash infra/scripts/local_mvp_report.sh

sqlite-final-docs:
	@echo "Read README.md, docs/LOCAL_TESTING_GUIDE.md, docs/MASTER_ADMIN_USER_FLOW.md and docs/FINAL_PROJECT_AUDIT_AND_MISSING_PIECES.md"

production-p0-audit:
	bash infra/scripts/production_p0_audit.sh

production-p1-ux-check:
	bash infra/scripts/production_p1_ux_check.sh

production-p2-tenant-hardening-check:
	bash infra/scripts/production_p2_tenant_hardening_check.sh

local-repair-db:
	bash infra/scripts/local_repair_database.sh

production-p3-auth-check:
	bash infra/scripts/production_p3_auth_check.sh

production-p4-import-check:
	bash infra/scripts/production_p4_import_check.sh

production-p5-public-rendering-check:
	bash infra/scripts/production_p5_public_rendering_check.sh

production-p6-compliance-check:
	bash infra/scripts/production_p6_compliance_check.sh


production-p7-media-check:
	bash infra/scripts/production_p7_media_check.sh

production-p7-closeout-check:
	bash infra/scripts/production_p7_closeout_check.sh

production-p8-launch-check:
	bash infra/scripts/production_p8_launch_check.sh

production-p9-observability-check:
	bash infra/scripts/production_p9_observability_check.sh

production-p10-billing-check:
	bash infra/scripts/production_p10_billing_check.sh

production-p10-security-privacy-check:
	bash infra/scripts/production_p10_security_privacy_check.sh

production-p10-security-closeout-check:
	bash infra/scripts/production_p10_security_closeout_check.sh

production-p10-final-closeout-check:
	bash infra/scripts/production_p10_final_closeout_check.sh

production-p11-onboarding-check:
	bash infra/scripts/production_p11_onboarding_check.sh

production-p11-deployment-check:
	bash infra/scripts/production_p11_deployment_check.sh

production-p12-release-confidence-check:
	bash infra/scripts/production_p12_release_confidence_check.sh

production-p12-browser-e2e-check:
	bash infra/scripts/production_p12_browser_e2e_check.sh

production-p12-staging-smoke-check:
	bash infra/scripts/production_p12_staging_smoke_check.sh

local-e2e-smoke:
	bash infra/scripts/local_e2e_smoke.sh

local-acceptance:
	docker compose run --rm api python manage.py seed_local_acceptance
	docker compose run --rm web npm run e2e:local-acceptance

production-p12-release-evidence-check:
	bash infra/scripts/production_p12_release_evidence_check.sh

local-l6-acceptance:
	bash infra/scripts/local_l6_acceptance.sh

local-l7-pilot-readiness:
	bash infra/scripts/local_l7_pilot_readiness.sh

local-pilot-walkthrough:
	@echo "Open docs/LOCAL_PILOT_WALKTHROUGH_PACKAGE.md"
	@echo "Then open http://localhost:3000/dashboard/platform/pilot-walkthrough"

local-pilot-feedback:
	@echo "Open docs/LOCAL_PILOT_FEEDBACK_PACKAGE.md"
	@echo "Then open http://localhost:3000/dashboard/platform/pilot-feedback"

local-sample-audit:
	docker compose run --rm api python manage.py audit_demo_sample_websites --format markdown --fail-on-gaps
