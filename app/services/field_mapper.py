"""Semantic-to-physical field mapper (working-plan.md section 19: map_semantic_fields)."""
from __future__ import annotations

from app.models.dashboard_spec import DashboardSpec
from app.models.semantic_model import SemanticModel


def _referenced_field_names(spec: DashboardSpec) -> set[str]:
    names: set[str] = set()
    for dashboard_filter in spec.filters:
        names.add(dashboard_filter.field)
    for page in spec.pages:
        for component in page.components:
            if component.metric:
                names.add(component.metric)
            if component.metrics:
                names.update(component.metrics)
            if component.dimension:
                names.add(component.dimension)
    return names


def map_semantic_fields(spec: DashboardSpec, semantic_model: SemanticModel) -> dict[str, dict[str, str]]:
    """Return {semantic_name: {physical_field, type, kind, [aggregation]}} for every field the spec touches."""
    mapping: dict[str, dict[str, str]] = {}
    for name in _referenced_field_names(spec):
        if name in semantic_model.metrics:
            metric = semantic_model.metrics[name]
            mapping[name] = {
                "physical_field": metric.field,
                "type": metric.type,
                "kind": "metric",
                "aggregation": metric.aggregation,
            }
        elif name in semantic_model.dimensions:
            dimension = semantic_model.dimensions[name]
            mapping[name] = {
                "physical_field": dimension.field,
                "type": dimension.type,
                "kind": "dimension",
            }
    return mapping
