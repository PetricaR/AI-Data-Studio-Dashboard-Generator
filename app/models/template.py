"""Template registry models (working-plan.md sections 13-15)."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.models.dashboard_spec import ChartType, DashboardType


class TemplateDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_id: str
    report_id: str
    description: str
    dashboard_type: DashboardType
    required_fields: list[str] = Field(default_factory=list)
    supported_chart_types: list[ChartType] = Field(default_factory=list)
    max_components_per_page: int = 8
    default_page_id: str | None = None
