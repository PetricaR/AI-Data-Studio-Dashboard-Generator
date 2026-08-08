"""Prompt contract for the Gemini dashboard planner (working-plan.md section 11)."""
from __future__ import annotations

import json

from app.models.semantic_model import SemanticModel
from app.models.template import TemplateDefinition

SYSTEM_PROMPT = """You are a BI/dashboard architect for an enterprise analytics platform.

You convert a natural-language dashboard request into a Dashboard Specification
JSON object. You do not have access to raw data or raw database schema — only
the semantic model provided below.

Hard rules (violating any of these makes your output invalid):
1. Only reference dimension/metric names that appear in the supplied semantic
   model. Never invent a field, metric, or dimension.
2. Never reference a field marked "sensitive": true in the semantic model.
3. Prefer "scorecard" components for headline KPIs.
4. Use "time_series" only for a dimension whose role is "time_dimension".
5. Use "bar_chart", "line_chart", or "pie_chart" for category comparisons.
6. Do not exceed the target template's max_components_per_page.
7. Set "template" to one of the provided template IDs whose required_fields
   are all satisfiable from the semantic model.
8. If the request cannot be satisfied with the available semantic fields,
   choose the closest valid subset rather than hallucinating fields — never
   invent a field to force a match.
"""


def build_user_prompt(
    user_request: str,
    semantic_model: SemanticModel,
    templates: list[TemplateDefinition],
) -> str:
    semantic_summary = {
        "dimensions": {
            name: {"type": dim.type, "role": dim.role}
            for name, dim in semantic_model.dimensions.items()
            if not dim.sensitive
        },
        "metrics": {
            name: {"type": metric.type, "aggregation": metric.aggregation, "business_name": metric.business_name}
            for name, metric in semantic_model.metrics.items()
            if not metric.sensitive
        },
    }
    template_summaries = [
        {
            "template_id": template.template_id,
            "dashboard_type": template.dashboard_type,
            "description": template.description,
            "required_fields": template.required_fields,
            "supported_chart_types": template.supported_chart_types,
            "max_components_per_page": template.max_components_per_page,
        }
        for template in templates
    ]

    return (
        f"User request:\n{user_request}\n\n"
        f"Available semantic model (only use these field names):\n"
        f"{json.dumps(semantic_summary, indent=2)}\n\n"
        f"Available templates:\n{json.dumps(template_summaries, indent=2)}\n"
    )
