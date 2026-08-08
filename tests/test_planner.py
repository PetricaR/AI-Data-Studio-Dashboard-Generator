import json
from types import SimpleNamespace

from app.services.planner import DashboardPlanner
from app.models.template import TemplateDefinition

_SPEC_JSON = {
    "dashboard": {"title": "Sales Performance", "type": "executive"},
    "template": "executive_sales",
    "pages": [
        {
            "name": "Executive Overview",
            "components": [
                {"type": "scorecard", "title": "Revenue", "metric": "revenue"},
                {"type": "time_series", "title": "Revenue Trend", "dimension": "date", "metric": "revenue"},
            ],
        }
    ],
    "filters": [{"type": "date_range", "field": "date"}],
}


class _FakeModels:
    def __init__(self):
        self.last_call_kwargs: dict | None = None

    def generate_content(self, **kwargs):
        self.last_call_kwargs = kwargs
        return SimpleNamespace(text=json.dumps(_SPEC_JSON))


class _FakeGenAIClient:
    def __init__(self):
        self.models = _FakeModels()


def test_planner_returns_parsed_dashboard_spec(semantic_model):
    client = _FakeGenAIClient()
    planner = DashboardPlanner(client, "gemini-3.6-flash")
    template = TemplateDefinition(
        template_id="executive_sales",
        report_id="b9beea92-3fdc-45e9-98a8-d29b9c42f3bc",
        description="Executive sales dashboard",
        dashboard_type="executive",
        required_fields=["date", "revenue"],
        supported_chart_types=["scorecard", "time_series"],
    )

    spec = planner.plan("Create an executive sales dashboard", semantic_model, [template])

    assert spec.dashboard.title == "Sales Performance"
    assert spec.template == "executive_sales"
    assert spec.pages[0].components[0].metric == "revenue"

    call_kwargs = client.models.last_call_kwargs
    assert call_kwargs["model"] == "gemini-3.6-flash"
    assert "Create an executive sales dashboard" in call_kwargs["contents"]
    assert "customer_email" not in call_kwargs["contents"]  # sensitive field never sent to the model
