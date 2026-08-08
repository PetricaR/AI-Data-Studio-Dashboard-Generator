"""End-to-end pipeline test using the real config/ files with faked GCP clients.

Exercises working-plan.md section 23's acceptance criteria in one pass: schema
discovery -> semantic model -> Gemini planning -> validation -> template
selection -> Linking API URL -> audit persistence.
"""
import json
from types import SimpleNamespace

from app.models.api import GenerateDashboardRequest
from app.services.audit import LocalJsonlAuditStore
from app.services.compiler import DashboardCompiler
from app.services.planner import DashboardPlanner
from app.tools.templates import TemplateRegistry

_SPEC_JSON = {
    "dashboard": {"title": "Executive Energy Dashboard", "type": "executive"},
    "template": "energy_overview",
    "pages": [
        {
            "name": "Executive Overview",
            "components": [
                {"type": "scorecard", "title": "Day-Ahead Price", "metric": "day_ahead_price"},
                {"type": "scorecard", "title": "Actual Load", "metric": "load_actual"},
                {"type": "time_series", "title": "Day-Ahead Price Trend", "dimension": "date", "metric": "day_ahead_price"},
                {
                    "type": "bar_chart",
                    "title": "Solar vs Wind by Interval",
                    "dimension": "interval",
                    "metrics": ["generation_solar", "generation_wind_onshore"],
                },
            ],
        }
    ],
    "filters": [{"type": "date_range", "field": "date"}],
}

_SCHEMA_ROWS = [
    SimpleNamespace(
        table_name="v_raw_entsoe_joined",
        column_name=col,
        data_type=dtype,
        is_nullable="YES",
        is_partitioning_column="NO",
    )
    for col, dtype in [
        ("date", "DATE"),
        ("timestamp", "TIMESTAMP"),
        ("interval", "INT64"),
        ("dap_day_ahead_prices", "FLOAT64"),
        ("load_actual_load", "FLOAT64"),
        ("gen_solar", "FLOAT64"),
        ("gen_wind_onshore", "FLOAT64"),
    ]
]


class _FakeQueryJob:
    def result(self):
        return _SCHEMA_ROWS


class _FakeBigQueryClient:
    def query(self, query, job_config=None):
        return _FakeQueryJob()


class _FakeGenAIClient:
    def __init__(self):
        self.models = SimpleNamespace(generate_content=lambda **kwargs: SimpleNamespace(text=json.dumps(_SPEC_JSON)))


def test_full_pipeline_succeeds_with_real_config(tmp_path):
    registry = TemplateRegistry.from_yaml("config/templates.yaml")
    planner = DashboardPlanner(_FakeGenAIClient(), "gemini-3.6-flash")
    audit_store = LocalJsonlAuditStore(str(tmp_path / "audit.jsonl"))

    compiler = DashboardCompiler(
        bigquery_client=_FakeBigQueryClient(),
        planner=planner,
        template_registry=registry,
        audit_store=audit_store,
        allowed_bigquery_refs=["gcp-evolve-energy.raw_entsoe"],
        semantic_models_dir="config/semantic_models",
    )

    request = GenerateDashboardRequest(
        prompt="Create an executive energy dashboard showing day-ahead price and load trend.",
        project_id="gcp-evolve-energy",
        dataset_id="raw_entsoe",
        table_id="v_raw_entsoe_joined",
    )

    response = compiler.generate(request)

    assert response.status == "success"
    assert response.validation.valid
    assert response.template == "energy_overview"
    assert response.looker_studio_url.startswith("https://lookerstudio.google.com/reporting/create?")
    assert "b9beea92-3fdc-45e9-98a8-d29b9c42f3bc" in response.looker_studio_url
    assert response.field_mapping["day_ahead_price"]["physical_field"] == "dap_day_ahead_prices"

    audit_lines = (tmp_path / "audit.jsonl").read_text().strip().splitlines()
    assert len(audit_lines) == 1
    assert json.loads(audit_lines[0])["status"] == "success"


def test_pipeline_rejects_table_outside_allowlist(tmp_path):
    registry = TemplateRegistry.from_yaml("config/templates.yaml")
    planner = DashboardPlanner(_FakeGenAIClient(), "gemini-3.6-flash")
    audit_store = LocalJsonlAuditStore(str(tmp_path / "audit.jsonl"))

    compiler = DashboardCompiler(
        bigquery_client=_FakeBigQueryClient(),
        planner=planner,
        template_registry=registry,
        audit_store=audit_store,
        allowed_bigquery_refs=["some-other-project.other-dataset"],
        semantic_models_dir="config/semantic_models",
    )

    request = GenerateDashboardRequest(
        prompt="Create an executive sales dashboard.",
        project_id="my-project",
        dataset_id="sales",
        table_id="transactions",
    )

    response = compiler.generate(request)

    assert response.status == "rejected"
    assert not response.validation.valid
    assert response.validation.errors[0].code == "access_denied"
    assert response.looker_studio_url is None
