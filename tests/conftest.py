import pytest

from app.models.semantic_model import Dimension, Metric, SemanticModel
from app.models.template import TemplateDefinition


@pytest.fixture
def semantic_model() -> SemanticModel:
    return SemanticModel(
        project_id="my-project",
        dataset_id="sales",
        table_id="transactions",
        dimensions={
            "date": Dimension(field="transaction_date", type="DATE", role="time_dimension"),
            "store": Dimension(field="store_name", type="STRING", role="location_dimension"),
            "category": Dimension(field="category_name", type="STRING", role="product_dimension"),
            "customer_email": Dimension(
                field="customer_email", type="STRING", role="categorical_dimension", sensitive=True
            ),
        },
        metrics={
            "revenue": Metric(field="sales_amount", type="NUMERIC", aggregation="SUM", business_name="Revenue"),
            "margin": Metric(field="gross_margin", type="NUMERIC", aggregation="SUM", business_name="Gross Margin"),
        },
    )


@pytest.fixture
def executive_template() -> TemplateDefinition:
    return TemplateDefinition(
        template_id="executive_sales",
        report_id="b9beea92-3fdc-45e9-98a8-d29b9c42f3bc",
        default_page_id="TlJ0C",
        description="Executive sales dashboard",
        dashboard_type="executive",
        required_fields=["date", "revenue", "margin", "category", "store"],
        supported_chart_types=["scorecard", "time_series", "bar_chart", "table"],
        max_components_per_page=8,
    )
