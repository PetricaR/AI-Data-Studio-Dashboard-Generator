"""Optional ADK agent wrapper (working-plan.md sections 5, 18, 19).

working-plan.md section 18 explicitly says a single Gemini planner with
deterministic tools (app/services/planner.py + app/services/compiler.py) is
sufficient for the MVP, and that only a *mature* implementation needs full
two-agent ADK orchestration. The API in app/api/dashboard.py therefore calls
DashboardCompiler directly rather than routing through an ADK Runner.

This module wraps the same tool functions (get_bigquery_schema,
get_semantic_model, list_dashboard_templates/get_template) as ADK
FunctionTools on an LlmAgent, so the "mature" two-agent design from section 18
can be adopted later without redesigning the tool layer. It is not imported by
the FastAPI app and is not covered by the deterministic validator's
guarantees — treat it as a starting point for that later phase, not as a
tested request path.
"""
from __future__ import annotations

from app.config import get_settings
from app.tools.bigquery import get_bigquery_schema as _get_bigquery_schema
from app.tools.semantic_model import get_semantic_model as _get_semantic_model
from app.tools.templates import TemplateRegistry


def build_dashboard_agent():
    """Construct an ADK LlmAgent exposing the schema/semantic-model/template tools.

    Returns the agent only; wiring a Runner + SessionService and invoking it
    end-to-end still needs to be validated against a live ADK install before
    this path replaces the direct-compiler path used by the API.
    """
    from google.adk.agents import LlmAgent
    from google.adk.tools import FunctionTool

    settings = get_settings()
    registry = TemplateRegistry.from_yaml(settings.templates_config_path)

    def get_bigquery_schema(project_id: str, dataset_id: str, table_id: str) -> dict:
        from app.dependencies import get_bigquery_client

        schema = _get_bigquery_schema(get_bigquery_client(), project_id, dataset_id, table_id)
        return schema.model_dump()

    def get_semantic_model(project_id: str, dataset_id: str, table_id: str) -> dict:
        model = _get_semantic_model(
            project_id, dataset_id, table_id, semantic_models_dir=settings.semantic_models_dir
        )
        return model.model_dump()

    def list_dashboard_templates() -> list[dict]:
        return [t.model_dump() for t in registry.list_dashboard_templates()]

    def get_template(template_id: str) -> dict:
        return registry.get_template(template_id).model_dump()

    return LlmAgent(
        name="dashboard_data_analyst",
        model=settings.gemini_model,
        description="Inspects BigQuery schema, semantic model, and template registry for dashboard generation.",
        tools=[
            FunctionTool(get_bigquery_schema),
            FunctionTool(get_semantic_model),
            FunctionTool(list_dashboard_templates),
            FunctionTool(get_template),
        ],
    )
