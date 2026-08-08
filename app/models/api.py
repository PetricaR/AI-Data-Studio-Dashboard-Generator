"""API contract for POST /generate-dashboard (working-plan.md section 21)."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.models.dashboard_spec import DashboardSpec
from app.models.validation import ValidationResult


class GenerateDashboardRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str
    project_id: str
    dataset_id: str
    table_id: str
    template_preference: str | None = None


class GenerateDashboardResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str
    template: str | None = None
    dashboard_spec: DashboardSpec | None = None
    field_mapping: dict[str, dict[str, str]] = {}
    looker_studio_url: str | None = None
    validation: ValidationResult
