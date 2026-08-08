"""The Dashboard Specification contract (working-plan.md section 9).

This is the application's own stable JSON contract between the LLM and the
dashboard compiler. It is intentionally NOT a Looker Studio internal report
format (see working-plan.md section 2).
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DashboardType = Literal["executive", "analytical", "customer_analytics"]

ChartType = Literal[
    "scorecard",
    "time_series",
    "bar_chart",
    "line_chart",
    "pie_chart",
    "table",
    "geo_map",
]

FilterType = Literal["date_range", "dropdown"]


class DashboardMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    type: DashboardType


class Component(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: ChartType
    title: str
    metric: str | None = None
    metrics: list[str] | None = None
    dimension: str | None = None


class Page(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    components: list[Component] = Field(min_length=1)


class DashboardFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: FilterType
    field: str


class DashboardSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dashboard: DashboardMeta
    template: str
    pages: list[Page] = Field(min_length=1)
    filters: list[DashboardFilter] = Field(default_factory=list)
