"""Read-only, cost-capped ad-hoc SQL tool (working-plan.md section 17).

"Never allow arbitrary model-generated SQL to execute against production
without a SQL policy/validator, cost limits and IAM restrictions." This
module is that validator. No SQL parsing is done here — instead every query
is dry-run first (free, synchronous, no billing) and BigQuery's own analysis
of the query is used to check statement type, referenced tables, and
estimated cost before the query is ever actually executed.

Note: if a query targets a VIEW, BigQuery's dry-run reports the view's
*underlying base tables* in referenced_tables, not the view itself. A
dataset-level allowlist entry (e.g. "project.dataset") covers this
correctly since the base tables live in the same dataset; a table-level
entry naming only the view would not.
"""
from __future__ import annotations

import datetime
import decimal
from typing import Protocol

from app.tools.access_control import AccessDeniedError


class QuerySafetyError(Exception):
    pass


class NonSelectQueryError(QuerySafetyError):
    pass


class QueryTooExpensiveError(QuerySafetyError):
    pass


class BigQueryClientProtocol(Protocol):
    def query(self, query: str, job_config: object | None = None) -> object: ...


def _json_safe(value):
    """BigQuery rows can contain date/datetime/Decimal values that aren't
    natively JSON-serializable — but this dict is handed back to an LLM
    (as a tool result) or an HTTP client, both of which need JSON."""
    if isinstance(value, (datetime.date, datetime.datetime, datetime.time)):
        return value.isoformat()
    if isinstance(value, decimal.Decimal):
        return float(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def _table_ref_allowed(table_ref, allowed_refs: list[str]) -> bool:
    full_ref = f"{table_ref.project}.{table_ref.dataset_id}.{table_ref.table_id}"
    dataset_ref = f"{table_ref.project}.{table_ref.dataset_id}"
    return full_ref in allowed_refs or dataset_ref in allowed_refs


def run_sql_query(
    client: BigQueryClientProtocol,
    sql: str,
    *,
    allowed_refs: list[str],
    max_bytes_billed: int,
    max_result_rows: int,
) -> dict:
    from google.cloud import bigquery

    dry_run_job = client.query(sql, job_config=bigquery.QueryJobConfig(dry_run=True))

    if dry_run_job.statement_type != "SELECT":
        raise NonSelectQueryError(
            f"Only SELECT queries are allowed, got statement_type={dry_run_job.statement_type!r}."
        )

    for table_ref in dry_run_job.referenced_tables or []:
        if not _table_ref_allowed(table_ref, allowed_refs):
            raise AccessDeniedError(
                f"Query references '{table_ref.project}.{table_ref.dataset_id}.{table_ref.table_id}', "
                "which is not in the allowlisted datasets/tables (DASHBOARD_ALLOWED_BIGQUERY_REFS)."
            )

    if dry_run_job.total_bytes_processed > max_bytes_billed:
        raise QueryTooExpensiveError(
            f"Query would process {dry_run_job.total_bytes_processed} bytes, "
            f"exceeding the {max_bytes_billed}-byte limit (DASHBOARD_MAX_QUERY_BYTES_BILLED)."
        )

    job_config = bigquery.QueryJobConfig(maximum_bytes_billed=max_bytes_billed)
    query_job = client.query(sql, job_config=job_config)
    rows_iter = query_job.result()

    rows: list[dict] = []
    truncated = False
    for i, row in enumerate(rows_iter):
        if i >= max_result_rows:
            truncated = True
            break
        rows.append({key: _json_safe(value) for key, value in row.items()})

    return {
        "rows": rows,
        "row_count": len(rows),
        "truncated": truncated,
        "bytes_processed": query_job.total_bytes_processed,
    }
