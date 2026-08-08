"""Conversational data-analyst ADK agent (working-plan.md sections 5, 17, 18).

working-plan.md section 18's "mature implementation": Agent 1 — Data Analyst
understands the request, inspects schema, selects metrics/dimensions,
optionally runs validated SQL. This agent covers that role for ad-hoc
exploration (get_bigquery_schema, get_semantic_model, run_sql_query) and then
hands off to the *existing, already-tested* DashboardCompiler pipeline via
the generate_dashboard tool once the user has decided what to visualize — it
does not re-implement dashboard generation itself.

run_sql_query (app/tools/query.py) is read-only, allowlist-checked, and
cost-capped per section 17: "Never allow arbitrary model-generated SQL to
execute against production without a SQL policy/validator, cost limits and
IAM restrictions."

Discoverable by the `adk` CLI via adk_agents/data_analyst/agent.py, which
imports build_data_analyst_agent() and exposes it as `root_agent`. Not
imported by the FastAPI app (app/api/dashboard.py calls DashboardCompiler
directly, per section 18's MVP guidance) — this is a separate, additional
entry point for open-ended conversational analysis.
"""
from __future__ import annotations

from app.config import get_settings
from app.tools.bigquery import get_bigquery_schema as _get_bigquery_schema
from app.tools.semantic_model import get_semantic_model as _get_semantic_model
from app.tools.templates import TemplateRegistry

INSTRUCTION = """You are a BigQuery data analyst for an energy/BI platform. You operate in two phases:

1. EXPLORATION: help the user understand and analyze the data.
   - Use get_bigquery_schema and get_semantic_model to see what tables and
     business-meaningful fields are available.
   - Use run_sql_query for ad-hoc analysis (aggregations, filters, joins)
     that goes beyond the semantic model's fixed vocabulary. It only allows
     read-only SELECT statements against allowlisted data, with a hard cost
     cap. If it returns an error, explain the error to the user plainly
     instead of blindly retrying variations.
   - Never invent field or table names. If something isn't in the schema,
     the semantic model, or reachable via a valid SELECT query, say so.

2. DASHBOARD HAND-OFF: once the user confirms what they want visualized,
   call generate_dashboard with a clear natural-language description of
   exactly what to chart (which metrics, dimensions, and any chart-type
   preference the user stated) plus the project/dataset/table. This
   delegates to the existing, validated dashboard generation pipeline — do
   not attempt to construct a dashboard spec or a Looker Studio URL
   yourself. Report back whatever it returns, including any validation
   errors, plainly.
"""


def build_data_analyst_agent():
    """Construct the ADK LlmAgent for conversational BigQuery analysis + dashboard hand-off."""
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

    def run_sql_query(sql: str) -> dict:
        """Run a read-only SELECT query. Rejects non-SELECT statements, tables
        outside the configured allowlist, and queries estimated to process more
        than the configured byte cap. Returns up to the configured max row count.
        """
        from app.dependencies import get_bigquery_client
        from app.tools.access_control import AccessDeniedError
        from app.tools.query import QuerySafetyError
        from app.tools.query import run_sql_query as _run_sql_query

        try:
            return _run_sql_query(
                get_bigquery_client(),
                sql,
                allowed_refs=settings.allowed_bigquery_refs,
                max_bytes_billed=settings.max_query_bytes_billed,
                max_result_rows=settings.max_query_result_rows,
            )
        except (QuerySafetyError, AccessDeniedError) as exc:
            return {"error": str(exc)}

    def generate_dashboard(prompt: str, project_id: str, dataset_id: str, table_id: str) -> dict:
        """Generate a validated dashboard and Looker Studio link from a natural-language
        description of what to visualize. Delegates to the same pipeline used by
        POST /generate-dashboard.
        """
        from app.dependencies import get_compiler
        from app.models.api import GenerateDashboardRequest

        request = GenerateDashboardRequest(
            prompt=prompt, project_id=project_id, dataset_id=dataset_id, table_id=table_id
        )
        return get_compiler().generate(request).model_dump()

    return LlmAgent(
        name="data_analyst",
        model=settings.gemini_model,
        description="Explores BigQuery data conversationally (schema, semantic model, ad-hoc SQL) "
        "and generates validated Looker Studio dashboards on request.",
        instruction=INSTRUCTION,
        tools=[
            FunctionTool(get_bigquery_schema),
            FunctionTool(get_semantic_model),
            FunctionTool(list_dashboard_templates),
            FunctionTool(get_template),
            FunctionTool(run_sql_query),
            FunctionTool(generate_dashboard),
        ],
    )
