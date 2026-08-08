"""Deterministic validator (working-plan.md section 12).

Gemini output must never be trusted without validation. Every check below maps
to one bullet in section 12. This module has no dependency on Gemini or
BigQuery clients so it can be fully unit-tested.
"""
from __future__ import annotations

from app.models.dashboard_spec import Component, DashboardSpec
from app.models.semantic_model import SemanticModel
from app.models.template import TemplateDefinition
from app.models.validation import ValidationIssue, ValidationResult

_DIMENSIONLESS_CHART_TYPES = {"scorecard"}
_TIME_SERIES_REQUIRED_ROLE = "time_dimension"
_CATEGORY_CHART_TYPES = {"bar_chart", "line_chart", "pie_chart"}


def _component_metrics(component: Component) -> list[str]:
    metrics = list(component.metrics or [])
    if component.metric:
        metrics.append(component.metric)
    return metrics


def validate_dashboard_spec(
    spec: DashboardSpec,
    semantic_model: SemanticModel,
    template: TemplateDefinition,
) -> ValidationResult:
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    allowed_metrics = semantic_model.allowed_metric_names()
    allowed_dimensions = semantic_model.allowed_dimension_names()
    max_components = template.max_components_per_page

    # Template required fields must all exist (and not be sensitive) in the semantic model.
    available_fields = allowed_metrics | allowed_dimensions
    for field in template.required_fields:
        if field not in available_fields:
            errors.append(
                ValidationIssue(
                    severity="error",
                    code="template_required_field_missing",
                    message=f"Template '{template.template_id}' requires field '{field}', "
                    "which is not available (or is marked sensitive) in the semantic model.",
                    path="template",
                )
            )

    for page_index, page in enumerate(spec.pages):
        path_prefix = f"pages[{page_index}]"

        if len(page.components) > max_components:
            errors.append(
                ValidationIssue(
                    severity="error",
                    code="too_many_components",
                    message=f"Page '{page.name}' has {len(page.components)} components, "
                    f"exceeding the template limit of {max_components}.",
                    path=path_prefix,
                )
            )

        for component_index, component in enumerate(page.components):
            component_path = f"{path_prefix}.components[{component_index}]"

            if component.type not in template.supported_chart_types:
                errors.append(
                    ValidationIssue(
                        severity="error",
                        code="unsupported_chart_type",
                        message=f"Chart type '{component.type}' is not supported by "
                        f"template '{template.template_id}'.",
                        path=component_path,
                    )
                )

            metrics = _component_metrics(component)
            if not metrics and component.type != "table":
                errors.append(
                    ValidationIssue(
                        severity="error",
                        code="missing_metric",
                        message=f"Component '{component.title}' does not reference any metric.",
                        path=component_path,
                    )
                )

            for metric_name in metrics:
                if metric_name not in semantic_model.metrics:
                    errors.append(
                        ValidationIssue(
                            severity="error",
                            code="unknown_metric",
                            message=f"Metric '{metric_name}' is not defined in the semantic model.",
                            path=component_path,
                        )
                    )
                elif metric_name not in allowed_metrics:
                    errors.append(
                        ValidationIssue(
                            severity="error",
                            code="sensitive_field_blocked",
                            message=f"Metric '{metric_name}' is classified as sensitive and "
                            "cannot be used in a generated dashboard.",
                            path=component_path,
                        )
                    )

            if component.dimension is not None:
                if component.type in _DIMENSIONLESS_CHART_TYPES:
                    warnings.append(
                        ValidationIssue(
                            severity="warning",
                            code="unexpected_dimension",
                            message=f"Chart type '{component.type}' does not use a dimension; "
                            f"'{component.dimension}' will be ignored.",
                            path=component_path,
                        )
                    )
                elif component.dimension not in semantic_model.dimensions:
                    errors.append(
                        ValidationIssue(
                            severity="error",
                            code="unknown_dimension",
                            message=f"Dimension '{component.dimension}' is not defined in the semantic model.",
                            path=component_path,
                        )
                    )
                elif component.dimension not in allowed_dimensions:
                    errors.append(
                        ValidationIssue(
                            severity="error",
                            code="sensitive_field_blocked",
                            message=f"Dimension '{component.dimension}' is classified as sensitive and "
                            "cannot be used in a generated dashboard.",
                            path=component_path,
                        )
                    )
                elif (
                    component.type == "time_series"
                    and component.dimension not in semantic_model.dimensions_with_role(_TIME_SERIES_REQUIRED_ROLE)
                ):
                    errors.append(
                        ValidationIssue(
                            severity="error",
                            code="chart_dimension_mismatch",
                            message=f"time_series component '{component.title}' requires a dimension with "
                            f"role '{_TIME_SERIES_REQUIRED_ROLE}', got '{component.dimension}'.",
                            path=component_path,
                        )
                    )
            elif component.type not in _DIMENSIONLESS_CHART_TYPES and component.type != "table":
                errors.append(
                    ValidationIssue(
                        severity="error",
                        code="missing_dimension",
                        message=f"Chart type '{component.type}' requires a dimension.",
                        path=component_path,
                    )
                )

    for filter_index, dashboard_filter in enumerate(spec.filters):
        filter_path = f"filters[{filter_index}]"
        if dashboard_filter.field not in semantic_model.dimensions:
            errors.append(
                ValidationIssue(
                    severity="error",
                    code="unknown_filter_field",
                    message=f"Filter references unknown dimension '{dashboard_filter.field}'.",
                    path=filter_path,
                )
            )
        elif dashboard_filter.field not in allowed_dimensions:
            errors.append(
                ValidationIssue(
                    severity="error",
                    code="sensitive_field_blocked",
                    message=f"Filter references sensitive dimension '{dashboard_filter.field}'.",
                    path=filter_path,
                )
            )

    return ValidationResult(valid=not errors, errors=errors, warnings=warnings)
