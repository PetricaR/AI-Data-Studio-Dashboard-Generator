"""Physical BigQuery schema models (working-plan.md section 7)."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ColumnInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    table_name: str
    column_name: str
    data_type: str
    is_nullable: bool
    is_partitioning_column: bool


class TableSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str
    dataset_id: str
    table_id: str
    columns: list[ColumnInfo]
