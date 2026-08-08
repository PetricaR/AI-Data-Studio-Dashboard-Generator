from app.models.dashboard_spec import (
    Component,
    DashboardFilter,
    DashboardMeta,
    DashboardSpec,
    Page,
)
from app.validation.dashboard_validator import validate_dashboard_spec


def _spec(**overrides) -> DashboardSpec:
    defaults = dict(
        dashboard=DashboardMeta(title="Sales Performance", type="executive"),
        template="executive_sales",
        pages=[
            Page(
                name="Executive Overview",
                components=[
                    Component(type="scorecard", title="Revenue", metric="revenue"),
                    Component(type="scorecard", title="Gross Margin", metric="margin"),
                    Component(type="time_series", title="Revenue Trend", dimension="date", metric="revenue"),
                    Component(type="bar_chart", title="Revenue by Category", dimension="category", metric="revenue"),
                ],
            )
        ],
        filters=[
            DashboardFilter(type="date_range", field="date"),
            DashboardFilter(type="dropdown", field="store"),
        ],
    )
    defaults.update(overrides)
    return DashboardSpec(**defaults)


def test_valid_spec_passes(semantic_model, executive_template):
    result = validate_dashboard_spec(_spec(), semantic_model, executive_template)
    assert result.valid, result.errors


def test_unknown_metric_is_rejected(semantic_model, executive_template):
    spec = _spec(
        pages=[Page(name="P", components=[Component(type="scorecard", title="X", metric="does_not_exist")])]
    )
    result = validate_dashboard_spec(spec, semantic_model, executive_template)
    assert not result.valid
    assert any(e.code == "unknown_metric" for e in result.errors)


def test_unknown_dimension_is_rejected(semantic_model, executive_template):
    spec = _spec(
        pages=[
            Page(
                name="P",
                components=[
                    Component(type="bar_chart", title="X", metric="revenue", dimension="not_a_real_dimension")
                ],
            )
        ]
    )
    result = validate_dashboard_spec(spec, semantic_model, executive_template)
    assert not result.valid
    assert any(e.code == "unknown_dimension" for e in result.errors)


def test_sensitive_dimension_is_blocked(semantic_model, executive_template):
    spec = _spec(
        pages=[
            Page(
                name="P",
                components=[
                    Component(type="bar_chart", title="X", metric="revenue", dimension="customer_email")
                ],
            )
        ]
    )
    result = validate_dashboard_spec(spec, semantic_model, executive_template)
    assert not result.valid
    assert any(e.code == "sensitive_field_blocked" for e in result.errors)


def test_sensitive_filter_field_is_blocked(semantic_model, executive_template):
    spec = _spec(filters=[DashboardFilter(type="dropdown", field="customer_email")])
    result = validate_dashboard_spec(spec, semantic_model, executive_template)
    assert not result.valid
    assert any(e.code == "sensitive_field_blocked" for e in result.errors)


def test_unsupported_chart_type_is_rejected(semantic_model, executive_template):
    spec = _spec(
        pages=[Page(name="P", components=[Component(type="geo_map", title="X", metric="revenue", dimension="store")])]
    )
    result = validate_dashboard_spec(spec, semantic_model, executive_template)
    assert not result.valid
    assert any(e.code == "unsupported_chart_type" for e in result.errors)


def test_time_series_requires_time_dimension(semantic_model, executive_template):
    spec = _spec(
        pages=[
            Page(
                name="P",
                components=[Component(type="time_series", title="X", metric="revenue", dimension="store")],
            )
        ]
    )
    result = validate_dashboard_spec(spec, semantic_model, executive_template)
    assert not result.valid
    assert any(e.code == "chart_dimension_mismatch" for e in result.errors)


def test_too_many_components_is_rejected(semantic_model, executive_template):
    components = [Component(type="scorecard", title=f"KPI {i}", metric="revenue") for i in range(9)]
    spec = _spec(pages=[Page(name="P", components=components)])
    result = validate_dashboard_spec(spec, semantic_model, executive_template)
    assert not result.valid
    assert any(e.code == "too_many_components" for e in result.errors)


def test_missing_template_required_field_is_rejected(semantic_model, executive_template):
    incomplete_model = semantic_model.model_copy(deep=True)
    del incomplete_model.metrics["margin"]
    result = validate_dashboard_spec(_spec(), incomplete_model, executive_template)
    assert not result.valid
    assert any(e.code == "template_required_field_missing" for e in result.errors)
