"""Template selection (working-plan.md section 13: Template Selector)."""
from __future__ import annotations

from app.models.semantic_model import SemanticModel
from app.models.template import TemplateDefinition
from app.tools.templates import TemplateNotFoundError, TemplateRegistry


class NoSuitableTemplateError(Exception):
    pass


def select_template(
    *,
    registry: TemplateRegistry,
    semantic_model: SemanticModel,
    dashboard_type: str | None = None,
    template_preference: str | None = None,
) -> TemplateDefinition:
    if template_preference:
        try:
            return registry.get_template(template_preference)
        except TemplateNotFoundError as exc:
            raise NoSuitableTemplateError(str(exc)) from exc

    available_fields = semantic_model.allowed_metric_names() | semantic_model.allowed_dimension_names()
    candidates = registry.list_dashboard_templates()
    if dashboard_type:
        candidates = [t for t in candidates if t.dashboard_type == dashboard_type] or candidates

    feasible = [t for t in candidates if set(t.required_fields).issubset(available_fields)]
    if not feasible:
        raise NoSuitableTemplateError(
            "No registered template's required_fields are fully satisfied by the semantic model."
        )

    # Prefer the template requiring the most fields (closest match to a rich dashboard)
    # among those the semantic model can actually satisfy.
    return max(feasible, key=lambda t: len(t.required_fields))
