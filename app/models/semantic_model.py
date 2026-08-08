"""Pydantic models for the controlled semantic layer (see working-plan.md section 8).

The semantic model is the only vocabulary Gemini is allowed to reference. Physical
BigQuery field names never reach the LLM directly.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

DimensionRole = Literal[
    "time_dimension",
    "location_dimension",
    "product_dimension",
    "categorical_dimension",
]

AggregationType = Literal["SUM", "AVG", "COUNT", "COUNT_DISTINCT", "MIN", "MAX"]

FieldType = Literal["STRING", "NUMERIC", "INTEGER", "DATE", "TIMESTAMP", "BOOLEAN"]


class Dimension(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str
    type: FieldType
    role: DimensionRole
    sensitive: bool = False


class Metric(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str
    type: FieldType
    aggregation: AggregationType
    business_name: str
    sensitive: bool = False


class SemanticModel(BaseModel):
    """Business-meaning layer for one BigQuery table, keyed by semantic name."""

    model_config = ConfigDict(extra="forbid")

    project_id: str
    dataset_id: str
    table_id: str
    dimensions: dict[str, Dimension] = Field(default_factory=dict)
    metrics: dict[str, Metric] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _require_at_least_one_field(self) -> "SemanticModel":
        if not self.dimensions and not self.metrics:
            raise ValueError("semantic model must define at least one dimension or metric")
        return self

    def allowed_dimension_names(self) -> set[str]:
        return {name for name, dim in self.dimensions.items() if not dim.sensitive}

    def allowed_metric_names(self) -> set[str]:
        return {name for name, metric in self.metrics.items() if not metric.sensitive}

    def dimensions_with_role(self, role: DimensionRole) -> set[str]:
        return {
            name
            for name, dim in self.dimensions.items()
            if dim.role == role and not dim.sensitive
        }
