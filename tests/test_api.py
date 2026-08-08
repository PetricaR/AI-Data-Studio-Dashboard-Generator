"""HTTP-layer test for POST /generate-dashboard.

Exercises the real FastAPI dependency-injection chain (app.dependencies.get_compiler)
through app.api.dashboard.router, unlike tests/test_compiler.py which calls
DashboardCompiler.generate() directly. This is the layer that caught a real bug:
get_compiler() previously took a bare `settings: Settings | None = None` parameter,
which FastAPI's dependency resolver mis-inferred as a second required body field
(the request body had to be wrapped as {"request": ..., "settings": ...} instead
of the flat DashboardSpec fields the API contract promises).
"""
from fastapi.testclient import TestClient

from app.dependencies import get_compiler
from app.main import app
from app.models.api import GenerateDashboardResponse
from app.models.validation import ValidationResult


class _StubCompiler:
    def generate(self, request):
        return GenerateDashboardResponse(status="success", validation=ValidationResult(valid=True))


def test_generate_dashboard_accepts_flat_json_body():
    app.dependency_overrides[get_compiler] = lambda: _StubCompiler()
    try:
        client = TestClient(app)
        response = client.post(
            "/generate-dashboard",
            json={
                "prompt": "Create an executive sales dashboard.",
                "project_id": "my-project",
                "dataset_id": "sales",
                "table_id": "transactions",
            },
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "success"
    finally:
        app.dependency_overrides.clear()
