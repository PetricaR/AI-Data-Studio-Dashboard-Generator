"""Orchestrates the full generate-dashboard pipeline (working-plan.md section 4, 22).

Request -> allowlist check -> schema inspection -> semantic model -> Gemini
planner -> deterministic validation -> template selection -> field mapping ->
Linking API URL -> audit persistence -> response.

Every exit path returns a well-formed GenerateDashboardResponse (fail-safe
per working-plan.md section 23: "the system fails safely when required
semantic fields are missing").
"""
from __future__ import annotations

from app.models.api import GenerateDashboardRequest, GenerateDashboardResponse
from app.models.validation import ValidationIssue, ValidationResult
from app.services.audit import AuditStore
from app.services.field_mapper import map_semantic_fields
from app.services.planner import DashboardPlanner
from app.services.template_selector import NoSuitableTemplateError, select_template
from app.tools.access_control import AccessDeniedError, ensure_table_allowed
from app.tools.bigquery import BigQueryClientProtocol, get_bigquery_schema
from app.tools.linking_api import BigQueryTableDataSource, build_looker_studio_link
from app.tools.semantic_model import SemanticModelNotFoundError, get_semantic_model
from app.tools.templates import TemplateNotFoundError, TemplateRegistry


def _rejected(code: str, message: str) -> GenerateDashboardResponse:
    return GenerateDashboardResponse(
        status="rejected",
        validation=ValidationResult(
            valid=False,
            errors=[ValidationIssue(severity="error", code=code, message=message)],
        ),
    )


class DashboardCompiler:
    def __init__(
        self,
        *,
        bigquery_client: BigQueryClientProtocol,
        planner: DashboardPlanner,
        template_registry: TemplateRegistry,
        audit_store: AuditStore,
        allowed_bigquery_refs: list[str],
        semantic_models_dir: str,
    ):
        self._bigquery_client = bigquery_client
        self._planner = planner
        self._templates = template_registry
        self._audit = audit_store
        self._allowed_bigquery_refs = allowed_bigquery_refs
        self._semantic_models_dir = semantic_models_dir

    def generate(self, request: GenerateDashboardRequest) -> GenerateDashboardResponse:
        try:
            ensure_table_allowed(
                request.project_id,
                request.dataset_id,
                request.table_id,
                allowed_refs=self._allowed_bigquery_refs,
            )
        except AccessDeniedError as exc:
            return _rejected("access_denied", str(exc))

        # Schema inspection is kept for audit context (working-plan.md section 3, step 2);
        # the semantic model, not the raw schema, is what actually constrains the planner.
        schema = get_bigquery_schema(
            self._bigquery_client, request.project_id, request.dataset_id, request.table_id
        )

        try:
            semantic_model = get_semantic_model(
                request.project_id,
                request.dataset_id,
                request.table_id,
                semantic_models_dir=self._semantic_models_dir,
            )
        except SemanticModelNotFoundError as exc:
            return _rejected("semantic_model_not_found", str(exc))

        templates = self._templates.list_dashboard_templates()
        spec = self._planner.plan(request.prompt, semantic_model, templates)

        template_id_candidate = request.template_preference or spec.template
        try:
            template = self._templates.get_template(template_id_candidate)
        except TemplateNotFoundError:
            try:
                template = select_template(
                    registry=self._templates,
                    semantic_model=semantic_model,
                    dashboard_type=spec.dashboard.type,
                )
            except NoSuitableTemplateError as exc:
                return _rejected("no_suitable_template", str(exc))

        from app.validation.dashboard_validator import validate_dashboard_spec

        validation = validate_dashboard_spec(spec, semantic_model, template)

        if not validation.valid:
            self._audit.persist_dashboard_run(
                {
                    "prompt": request.prompt,
                    "project_id": request.project_id,
                    "dataset_id": request.dataset_id,
                    "table_id": request.table_id,
                    "template": template.template_id,
                    "dashboard_spec": spec.model_dump(),
                    "validation": validation.model_dump(),
                    "status": "validation_failed",
                }
            )
            return GenerateDashboardResponse(
                status="validation_failed",
                template=template.template_id,
                dashboard_spec=spec,
                validation=validation,
            )

        field_mapping = map_semantic_fields(spec, semantic_model)

        datasource = BigQueryTableDataSource(
            project_id=request.project_id,
            dataset_id=request.dataset_id,
            table_id=request.table_id,
            datasource_name=f"{spec.dashboard.title} Data",
        )
        looker_studio_url = build_looker_studio_link(
            template, datasource, report_name=f"AI Dashboard - {spec.dashboard.title}"
        )

        self._audit.persist_dashboard_run(
            {
                "prompt": request.prompt,
                "project_id": request.project_id,
                "dataset_id": request.dataset_id,
                "table_id": request.table_id,
                "table_columns": [c.column_name for c in schema.columns],
                "template": template.template_id,
                "dashboard_spec": spec.model_dump(),
                "field_mapping": field_mapping,
                "validation": validation.model_dump(),
                "looker_studio_url": looker_studio_url,
                "status": "success",
            }
        )

        return GenerateDashboardResponse(
            status="success",
            template=template.template_id,
            dashboard_spec=spec,
            field_mapping=field_mapping,
            looker_studio_url=looker_studio_url,
            validation=validation,
        )
