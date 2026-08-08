"""BigQuery schema inspector (working-plan.md section 7 / ADK tool: get_bigquery_schema).

Only INFORMATION_SCHEMA.COLUMNS is read here — no customer data is queried.
The BigQuery client is injected so tests can supply a fake without touching GCP.
"""
from __future__ import annotations

from typing import Protocol

from app.models.schema import ColumnInfo, TableSchema
from app.tools.access_control import validate_identifier

_SCHEMA_QUERY_TEMPLATE = """
SELECT table_name, column_name, data_type, is_nullable, is_partitioning_column
FROM `{project_id}.{dataset_id}.INFORMATION_SCHEMA.COLUMNS`
WHERE table_name = @table_id
ORDER BY ordinal_position
"""


class BigQueryClientProtocol(Protocol):
    """Minimal surface of google.cloud.bigquery.Client this module depends on."""

    def query(self, query: str, job_config: object | None = None) -> object: ...


def get_bigquery_schema(
    client: BigQueryClientProtocol,
    project_id: str,
    dataset_id: str,
    table_id: str,
) -> TableSchema:
    from google.cloud import bigquery  # local import keeps the module importable without the SDK installed

    validate_identifier(project_id, label="project_id")
    validate_identifier(dataset_id, label="dataset_id")
    validate_identifier(table_id, label="table_id")

    query = _SCHEMA_QUERY_TEMPLATE.format(project_id=project_id, dataset_id=dataset_id)
    job_config = bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("table_id", "STRING", table_id)]
    )
    rows = client.query(query, job_config=job_config).result()

    columns = [
        ColumnInfo(
            table_name=row.table_name,
            column_name=row.column_name,
            data_type=row.data_type,
            is_nullable=(row.is_nullable == "YES"),
            is_partitioning_column=(row.is_partitioning_column == "YES"),
        )
        for row in rows
    ]

    if not columns:
        raise ValueError(f"Table '{project_id}.{dataset_id}.{table_id}' has no columns or does not exist")

    return TableSchema(project_id=project_id, dataset_id=dataset_id, table_id=table_id, columns=columns)
