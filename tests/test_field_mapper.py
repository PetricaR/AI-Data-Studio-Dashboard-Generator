from app.models.dashboard_spec import Component, DashboardFilter, DashboardMeta, DashboardSpec, Page
from app.services.field_mapper import map_semantic_fields


def test_map_semantic_fields_covers_metrics_dimensions_and_filters(semantic_model):
    spec = DashboardSpec(
        dashboard=DashboardMeta(title="Sales Performance", type="executive"),
        template="executive_sales",
        pages=[
            Page(
                name="Overview",
                components=[
                    Component(type="scorecard", title="Revenue", metric="revenue"),
                    Component(type="bar_chart", title="Revenue by Category", metric="revenue", dimension="category"),
                ],
            )
        ],
        filters=[DashboardFilter(type="date_range", field="date")],
    )

    mapping = map_semantic_fields(spec, semantic_model)

    assert mapping["revenue"] == {
        "physical_field": "sales_amount",
        "type": "NUMERIC",
        "kind": "metric",
        "aggregation": "SUM",
    }
    assert mapping["category"] == {"physical_field": "category_name", "type": "STRING", "kind": "dimension"}
    assert mapping["date"] == {"physical_field": "transaction_date", "type": "DATE", "kind": "dimension"}
    assert "margin" not in mapping
