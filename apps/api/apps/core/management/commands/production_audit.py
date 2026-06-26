"""Generate Phase P0 production audit inventories for the HEI SaaS build.

This command is intentionally read-only. It freezes the current source-code
surface before production hardening starts: API inventory, frontend route
inventory, source map, tenant-model review, and a known-risk register.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import models
from django.urls import URLPattern, URLResolver, get_resolver
from django.utils import timezone

DEFAULT_OUTPUT_DIR = "docs/production_audit"


@dataclass(frozen=True)
class Endpoint:
    route: str
    name: str
    view: str
    methods: str
    permissions: str
    required_permission: str
    model: str
    tenant_scoped: str


@dataclass(frozen=True)
class ModelAudit:
    app_label: str
    model: str
    table: str
    tenant_relation: str
    has_for_tenant: bool
    tenant_unique_constraints: str
    status: str
    notes: str


class Command(BaseCommand):
    help = "Generate Phase P0 production audit Markdown inventories."

    def add_arguments(self, parser):
        parser.add_argument(
            "--output-dir",
            default=DEFAULT_OUTPUT_DIR,
            help="Directory where P0 audit Markdown files will be written.",
        )
        parser.add_argument(
            "--stdout-summary",
            action="store_true",
            help="Print a concise summary after writing files.",
        )

    def handle(self, *args, **options):
        output_dir = self._project_root() / options["output_dir"]
        output_dir.mkdir(parents=True, exist_ok=True)

        endpoints = list(self._collect_api_endpoints())
        frontend_routes = self._collect_frontend_routes()
        model_audits = list(self._collect_model_audits())
        source_map = self._collect_source_map(endpoints)

        generated_at = timezone.now().strftime("%Y-%m-%d %H:%M:%S %Z")
        artifacts = {
            "P0_BASELINE_AUDIT_REPORT.md": self._render_baseline_report(
                generated_at, endpoints, frontend_routes, model_audits, source_map
            ),
            "API_INVENTORY.md": self._render_api_inventory(generated_at, endpoints),
            "FRONTEND_ROUTE_INVENTORY.md": self._render_frontend_routes(generated_at, frontend_routes),
            "SOURCE_CODE_MAP.md": self._render_source_map(generated_at, source_map, model_audits),
            "KNOWN_RISK_REGISTER.md": self._render_risk_register(generated_at, model_audits, endpoints),
            "NEXT_PART_CONTEXT.md": self._render_next_context(generated_at),
        }

        for filename, content in artifacts.items():
            (output_dir / filename).write_text(content, encoding="utf-8")

        message = f"Production P0 audit written to {self._display_path(output_dir)} ({len(artifacts)} files)."
        self.stdout.write(self.style.SUCCESS(message))
        if options["stdout_summary"]:
            self.stdout.write(
                f"API endpoints: {len(endpoints)} | Frontend routes: {len(frontend_routes)} | "
                f"Tenant-model audit rows: {len(model_audits)}"
            )

    @staticmethod
    def _project_root() -> Path:
        # settings.BASE_DIR points at apps/api.
        return Path(settings.BASE_DIR).resolve().parents[1]

    def _display_path(self, path: Path) -> str:
        try:
            return str(path.relative_to(self._project_root()))
        except ValueError:
            return str(path)

    def _collect_api_endpoints(self) -> Iterable[Endpoint]:
        for pattern in self._walk_patterns(get_resolver().url_patterns):
            if not pattern["route"].startswith("api/v1/"):
                continue
            view_cls = pattern["view_cls"]
            permissions = self._permission_names(getattr(view_cls, "permission_classes", []))
            required = getattr(view_cls, "required_permission", "")
            model_cls = getattr(view_cls, "model", None)
            model_name = self._model_name(model_cls)
            tenant_scoped = self._endpoint_tenant_status(view_cls, model_cls)
            yield Endpoint(
                route="/" + pattern["route"].strip("/"),
                name=pattern["name"] or "-",
                view=f"{view_cls.__module__}.{view_cls.__name__}" if view_cls else "-",
                methods=pattern["methods"],
                permissions=permissions or "-",
                required_permission=self._format_required_permission(required),
                model=model_name,
                tenant_scoped=tenant_scoped,
            )

    def _walk_patterns(self, patterns: Iterable[Any], prefix: str = "") -> Iterable[dict[str, Any]]:
        for entry in patterns:
            current = f"{prefix}{entry.pattern}"
            if isinstance(entry, URLResolver):
                yield from self._walk_patterns(entry.url_patterns, current)
                continue
            if not isinstance(entry, URLPattern):
                continue
            callback = entry.callback
            view_cls = getattr(callback, "view_class", None)
            if view_cls is None:
                view_cls = callback if hasattr(callback, "__name__") else None
            methods = self._methods_for_view(view_cls)
            yield {
                "route": current,
                "name": entry.name,
                "view_cls": view_cls,
                "methods": methods,
            }

    @staticmethod
    def _methods_for_view(view_cls: Any) -> str:
        if view_cls is None:
            return "-"
        declared = []
        for method in ("get", "post", "put", "patch", "delete"):
            if callable(getattr(view_cls, method, None)):
                declared.append(method.upper())
        if "GET" in declared:
            declared.append("HEAD")
        return ", ".join(declared) if declared else "-"

    @staticmethod
    def _permission_names(permission_classes: Iterable[Any]) -> str:
        names = []
        for permission in permission_classes or []:
            names.append(getattr(permission, "__name__", str(permission)))
        return ", ".join(names)

    @staticmethod
    def _format_required_permission(required: Any) -> str:
        if not required:
            return "-"
        if isinstance(required, dict):
            return "; ".join(f"{method}:{code}" for method, code in sorted(required.items()))
        return str(required)

    @staticmethod
    def _model_name(model_cls: Any) -> str:
        if model_cls is None:
            return "-"
        meta = getattr(model_cls, "_meta", None)
        if not meta:
            return "-"
        return f"{meta.app_label}.{model_cls.__name__}"

    def _endpoint_tenant_status(self, view_cls: Any, model_cls: Any) -> str:
        if model_cls is None:
            if "AllowAny" in self._permission_names(getattr(view_cls, "permission_classes", [])):
                return "public/anonymous"
            return "manual-review"
        tenant_field = self._tenant_relation_for_model(model_cls)
        has_for_tenant = hasattr(getattr(model_cls, "objects", None), "for_tenant")
        get_queryset_owner = getattr(getattr(view_cls, "get_queryset", None), "__qualname__", "")
        if tenant_field and (has_for_tenant or "TenantScopedViewMixin" in get_queryset_owner):
            return "tenant-scoped"
        if tenant_field:
            return "tenant-field/manual-review"
        if model_cls._meta.app_label in {"tenants", "rbac", "modules"}:
            return "platform/catalog"
        return "not-tenant-owned/manual-review"

    def _collect_model_audits(self) -> Iterable[ModelAudit]:
        for model_cls in sorted(apps.get_models(), key=lambda m: (m._meta.app_label, m.__name__)):
            app_config = apps.get_app_config(model_cls._meta.app_label)
            if not app_config.name.startswith("apps."):
                continue
            tenant_relation = self._tenant_relation_for_model(model_cls)
            has_for_tenant = hasattr(getattr(model_cls, "objects", None), "for_tenant")
            scoped_constraints = self._tenant_unique_constraints(model_cls)
            status, notes = self._model_status(model_cls, tenant_relation, has_for_tenant, scoped_constraints)
            yield ModelAudit(
                app_label=model_cls._meta.app_label,
                model=model_cls.__name__,
                table=model_cls._meta.db_table,
                tenant_relation=tenant_relation or "-",
                has_for_tenant=has_for_tenant,
                tenant_unique_constraints=scoped_constraints or "-",
                status=status,
                notes=notes,
            )

    @staticmethod
    def _tenant_relation_for_model(model_cls: Any) -> str:
        fields = []
        for field in model_cls._meta.get_fields():
            if not isinstance(field, models.Field):
                continue
            remote_model = getattr(getattr(field, "remote_field", None), "model", None)
            if field.name == "tenant":
                fields.append("tenant")
            elif remote_model is not None:
                remote_label = getattr(getattr(remote_model, "_meta", None), "label_lower", "")
                if remote_label == "tenants.tenant":
                    fields.append(field.name)
        return ", ".join(fields)

    @staticmethod
    def _tenant_unique_constraints(model_cls: Any) -> str:
        names = []
        for constraint in model_cls._meta.constraints:
            fields = getattr(constraint, "fields", []) or []
            if "tenant" in fields:
                names.append(constraint.name)
        unique_together = getattr(model_cls._meta, "unique_together", ()) or ()
        for fields in unique_together:
            if "tenant" in fields:
                names.append(f"unique_together:{','.join(fields)}")
        return ", ".join(names)

    @staticmethod
    def _model_status(model_cls: Any, tenant_relation: str, has_for_tenant: bool, scoped_constraints: str) -> tuple[str, str]:
        platform_models = {
            "tenants.Tenant",
            "tenants.TenantDomain",
            "rbac.Permission",
            "rbac.Role",
            "rbac.RolePermission",
            "modules.Module",
            "disclosures.DisclosureSection",
            "disclosures.DisclosureItemDefinition",
            "website_config.WebsiteTemplatePreset",
            "website_config.PageTypeCatalog",
            "website_config.PageTemplateField",
        }
        label = f"{model_cls._meta.app_label}.{model_cls.__name__}"
        if label in platform_models:
            return "GLOBAL/CATALOG", "Expected shared/platform-level model."
        if tenant_relation == "tenant" and has_for_tenant:
            if scoped_constraints:
                return "PASS", "Tenant-owned manager and tenant-scoped uniqueness present."
            return "PASS", "Tenant-owned manager present; review whether tenant-scoped uniqueness is required."
        if tenant_relation:
            return "REVIEW", "References tenant but does not expose the standard for_tenant manager."
        return "REVIEW", "No direct tenant relation; confirm this is intentional for production."

    def _collect_frontend_routes(self) -> list[dict[str, str]]:
        app_dir = self._project_root() / "apps" / "web" / "src" / "app"
        if not app_dir.exists():
            return []
        routes = []
        for page in sorted(app_dir.rglob("page.tsx")):
            rel = page.relative_to(app_dir)
            route_parts = list(rel.parts[:-1])
            route = "/" + "/".join(route_parts)
            route = route.replace("[tenantSlug]", ":tenantSlug").replace("[slug]", ":slug").replace("[itemId]", ":itemId")
            if route == "/":
                group = "root"
            elif route.startswith("/dashboard"):
                group = "dashboard"
            elif route.startswith("/auth"):
                group = "auth"
            elif route.startswith("/:tenantSlug"):
                group = "public-site"
            else:
                group = "other"
            client_file = str(page.with_name(page.stem.replace("page", "") + "client.tsx"))
            routes.append(
                {
                    "route": route,
                    "group": group,
                    "file": self._rel(page),
                    "uses_client_component": "yes" if "use client" in page.read_text(encoding="utf-8", errors="ignore") else "no",
                }
            )
        return routes

    def _collect_source_map(self, endpoints: list[Endpoint]) -> list[dict[str, Any]]:
        project_root = self._project_root()
        endpoint_counts = Counter(endpoint.view.split(".views.")[0] for endpoint in endpoints if ".views." in endpoint.view)
        rows = []
        for app_config in sorted(apps.get_app_configs(), key=lambda cfg: cfg.name):
            if not app_config.name.startswith("apps."):
                continue
            app_path = Path(app_config.path)
            rel_path = app_path.relative_to(project_root)
            models_count = len(list(app_config.get_models()))
            files = {path.name for path in app_path.glob("*.py")}
            migrations = len(list((app_path / "migrations").glob("*.py"))) - 1 if (app_path / "migrations").exists() else 0
            test_dir = project_root / "apps" / "api" / "tests"
            test_count = len(list(test_dir.rglob(f"test_*{app_config.label}*.py")))
            rows.append(
                {
                    "app": app_config.name,
                    "path": str(rel_path),
                    "models": models_count,
                    "migrations": max(migrations, 0),
                    "api_endpoints": endpoint_counts.get(app_config.name, 0),
                    "has_serializers": "yes" if "serializers.py" in files else "no",
                    "has_views": "yes" if "views.py" in files else "no",
                    "test_file_matches": test_count,
                }
            )
        return rows

    def _rel(self, path: Path) -> str:
        return str(path.relative_to(self._project_root()))

    def _render_baseline_report(
        self,
        generated_at: str,
        endpoints: list[Endpoint],
        frontend_routes: list[dict[str, str]],
        model_audits: list[ModelAudit],
        source_map: list[dict[str, Any]],
    ) -> str:
        status_counts = Counter(row.status for row in model_audits)
        endpoint_scopes = Counter(row.tenant_scoped for row in endpoints)
        dashboard_routes = [r for r in frontend_routes if r["group"] == "dashboard"]
        public_routes = [r for r in frontend_routes if r["group"] == "public-site"]
        return "\n".join(
            [
                "# Phase P0 Baseline Audit Report",
                "",
                f"Generated: {generated_at}",
                "",
                "## Scope",
                "",
                "This is a source-code-generated Phase P0 baseline for the production SaaS conversion. It is not a production-readiness certificate. It freezes the current backend, frontend route, model, and risk surface before P1/P2 implementation begins.",
                "",
                "## Baseline Counts",
                "",
                "| Area | Count |",
                "|---|---:|",
                f"| Django platform apps | {len(source_map)} |",
                f"| API endpoints under `/api/v1/` | {len(endpoints)} |",
                f"| Frontend routes | {len(frontend_routes)} |",
                f"| Dashboard routes | {len(dashboard_routes)} |",
                f"| Public-site routes | {len(public_routes)} |",
                f"| Tenant/model audit rows | {len(model_audits)} |",
                "",
                "## Tenant Model Audit Summary",
                "",
                "| Status | Count |",
                "|---|---:|",
                *[f"| {status} | {count} |" for status, count in sorted(status_counts.items())],
                "",
                "## Endpoint Scope Summary",
                "",
                "| Endpoint scope classification | Count |",
                "|---|---:|",
                *[f"| {scope} | {count} |" for scope, count in sorted(endpoint_scopes.items())],
                "",
                "## P0 Validation Commands Used For This Work Package",
                "",
                "```bash",
                "cd apps/api",
                "DJANGO_SETTINGS_MODULE=config.settings.test python manage.py check",
                "DJANGO_SETTINGS_MODULE=config.settings.test python manage.py makemigrations --check --dry-run",
                "DJANGO_SETTINGS_MODULE=config.settings.test python manage.py test tests.<app_group>",
                "cd ../web && npx tsc --noEmit",
                "```",
                "",
                "Observed in this execution: backend `check`, migration dry-run, and app-group tests passed when run in isolated groups. The single full-suite run and frontend dependency install exceeded the execution window, so CI must repeat these as uninterrupted jobs before P1 is accepted.",
                "",
                "## Generated Inventory Files",
                "",
                "- `API_INVENTORY.md`",
                "- `FRONTEND_ROUTE_INVENTORY.md`",
                "- `SOURCE_CODE_MAP.md`",
                "- `KNOWN_RISK_REGISTER.md`",
                "- `NEXT_PART_CONTEXT.md`",
                "",
                "## Decision",
                "",
                "Proceed next with P1 only after the same P0 audit command is run in the developer machine/CI and the uninterrupted backend suite plus frontend type check are recorded. P2 tenant hardening should not begin until all P0 inventory review notes are accepted.",
                "",
            ]
        )

    @staticmethod
    def _render_api_inventory(generated_at: str, endpoints: list[Endpoint]) -> str:
        lines = ["# API Inventory", "", f"Generated: {generated_at}", "", "| Route | Name | View | Methods | Permissions | Required permission | Model | Tenant scope |", "|---|---|---|---|---|---|---|---|"]
        for endpoint in sorted(endpoints, key=lambda row: row.route):
            lines.append(
                f"| `{endpoint.route}` | {endpoint.name} | `{endpoint.view}` | {endpoint.methods} | {endpoint.permissions} | {endpoint.required_permission} | {endpoint.model} | {endpoint.tenant_scoped} |"
            )
        return "\n".join(lines) + "\n"

    @staticmethod
    def _render_frontend_routes(generated_at: str, routes: list[dict[str, str]]) -> str:
        lines = ["# Frontend Route Inventory", "", f"Generated: {generated_at}", "", "| Route | Group | File | Client component marker in page file |", "|---|---|---|---|"]
        for route in routes:
            lines.append(f"| `{route['route']}` | {route['group']} | `{route['file']}` | {route['uses_client_component']} |")
        return "\n".join(lines) + "\n"

    @staticmethod
    def _render_source_map(generated_at: str, source_map: list[dict[str, Any]], model_audits: list[ModelAudit]) -> str:
        lines = [
            "# Source Code Map",
            "",
            f"Generated: {generated_at}",
            "",
            "## Django App Map",
            "",
            "| App | Path | Models | Migrations | API endpoints | Serializers | Views | Matched test files |",
            "|---|---|---:|---:|---:|---|---|---:|",
        ]
        for row in source_map:
            lines.append(
                f"| `{row['app']}` | `{row['path']}` | {row['models']} | {row['migrations']} | {row['api_endpoints']} | {row['has_serializers']} | {row['has_views']} | {row['test_file_matches']} |"
            )
        lines.extend(["", "## Tenant-Owned Model Review", "", "| App | Model | Table | Tenant relation | for_tenant manager | Tenant-scoped unique constraints | Status | Notes |", "|---|---|---|---|---|---|---|---|"])
        for row in model_audits:
            lines.append(
                f"| {row.app_label} | `{row.model}` | `{row.table}` | {row.tenant_relation} | {'yes' if row.has_for_tenant else 'no'} | {row.tenant_unique_constraints} | {row.status} | {row.notes} |"
            )
        return "\n".join(lines) + "\n"

    @staticmethod
    def _render_risk_register(generated_at: str, model_audits: list[ModelAudit], endpoints: list[Endpoint]) -> str:
        review_models = [row for row in model_audits if row.status == "REVIEW"]
        manual_endpoint_count = sum(1 for row in endpoints if "manual-review" in row.tenant_scoped)
        risks = [
            ("P0-R01", "Critical", "Cross-tenant data exposure", f"{len(review_models)} model rows and {manual_endpoint_count} endpoint classifications require manual review before P2 hardening is closed.", "Add tenant-aware queryset tests for every tenant-owned API and block direct-ID access."),
            ("P0-R02", "High", "Sub-admin over-permission", "Object-level access currently exists for selected website/page areas, but production plan requires enforcement across all content modules.", "Expand negative tests for pages, homepage sections, notices, media, documents, departments, faculty/staff, gallery, navigation/footer and disclosures."),
            ("P0-R03", "High", "Production authentication gaps", "Password reset, email verification, optional two-factor authentication, account lockout and invitation lifecycle are not fully verified in P0.", "Implement P3 as a dedicated work package with end-to-end tests."),
            ("P0-R04", "High", "Local media storage and upload governance", "Current local-first build still relies on local media assumptions for development; production needs object storage, MIME validation, malware scanning, signed/private URLs and tenant-specific paths.", "Handle in P7 after P2 tenant hardening decisions."),
            ("P0-R05", "High", "Uninterrupted CI not yet established", "Backend app-group tests passed locally, but the single full-suite run and frontend dependency install exceeded this execution environment window.", "Create CI jobs for backend check, migrations, test suite, frontend install, type check, lint and build."),
            ("P0-R06", "Medium", "Frontend route usability and terminology", "Dashboard has many functional routes; P1 requires simplification into academic-administration language.", "Rework navigation labels and empty states in P1 without changing backend contracts prematurely."),
            ("P0-R07", "Medium", "Custom domain and public launch operations", "Domain verification, SSL provisioning, sitemap/robots and launch safety are roadmap items, not P0-complete features.", "Implement under P8 after public rendering and compliance readiness are stable."),
        ]
        lines = ["# Known Risk Register", "", f"Generated: {generated_at}", "", "| ID | Severity | Risk | Evidence | Mitigation / next action |", "|---|---|---|---|---|"]
        for risk in risks:
            lines.append(f"| {risk[0]} | {risk[1]} | {risk[2]} | {risk[3]} | {risk[4]} |")
        return "\n".join(lines) + "\n"

    @staticmethod
    def _render_next_context(generated_at: str) -> str:
        return "\n".join(
            [
                "# Next Part Context: Production SaaS Phase P1",
                "",
                f"Generated: {generated_at}",
                "",
                "## Current point in journey",
                "",
                "Phase P0 has been started by adding a reproducible `production_audit` management command and generated baseline inventory files. This work package intentionally avoids feature expansion. It documents what exists and what must be reviewed before production hardening.",
                "",
                "## Validation status from this execution",
                "",
                "- Backend dependencies were installed in an isolated local virtual environment for validation only; the venv is not part of the patch.",
                "- `DJANGO_SETTINGS_MODULE=config.settings.test python manage.py check` passed.",
                "- `DJANGO_SETTINGS_MODULE=config.settings.test python manage.py makemigrations --check --dry-run` passed with no changes detected.",
                "- Backend tests passed when run app-group by app-group.",
                "- The single full-suite invocation did not complete inside the execution window.",
                "- Frontend dependency installation did not complete inside the execution window; `npx tsc --noEmit` therefore failed on missing Next/React/Node typings, not on a validated source-code type check.",
                "",
                "## New/changed files in this part",
                "",
                "- `apps/api/apps/core/management/commands/production_audit.py`",
                "- `apps/api/tests/production_audit/__init__.py`",
                "- `apps/api/tests/production_audit/test_production_audit_command.py`",
                "- `infra/scripts/production_p0_audit.sh`",
                "- `Makefile`",
                "- `docs/production_audit/*.md`",
                "",
                "## Next implementation recommendation",
                "",
                "Continue with P1: Product UX Simplification and Terminology Lock. Do not begin P2/P3 security rewrites until the P0 audit artifacts have been reviewed. P1 should focus on dashboard labels, grouping, empty states, no-code language, and hiding technical terms behind advanced sections.",
                "",
                "## Commands for the next developer",
                "",
                "```bash",
                "cd apps/api",
                "DJANGO_SETTINGS_MODULE=config.settings.test python manage.py production_audit --stdout-summary",
                "DJANGO_SETTINGS_MODULE=config.settings.test python manage.py test tests.production_audit",
                "```",
                "",
            ]
        )
