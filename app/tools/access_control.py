"""Dataset/table allowlist enforcement (working-plan.md section 24).

Project/dataset/table identifiers end up interpolated directly into
INFORMATION_SCHEMA SQL (BigQuery does not support query-parameterizing
identifiers), so every identifier is validated against a strict character
allowlist *and* against the configured ref allowlist before it ever reaches
a query string.
"""
from __future__ import annotations

import re

_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9_-]{1,1024}$")


class AccessDeniedError(Exception):
    """Raised when a caller requests a project/dataset/table outside the allowlist."""


def validate_identifier(value: str, *, label: str) -> str:
    if not _IDENTIFIER_RE.match(value):
        raise AccessDeniedError(f"Invalid {label} identifier: {value!r}")
    return value


def ensure_table_allowed(
    project_id: str,
    dataset_id: str,
    table_id: str,
    *,
    allowed_refs: list[str],
) -> None:
    """Raise AccessDeniedError unless the table (or its dataset) is allowlisted.

    An allowlist entry of 'project.dataset' authorizes every table in that
    dataset; 'project.dataset.table' authorizes only that table.
    """
    validate_identifier(project_id, label="project_id")
    validate_identifier(dataset_id, label="dataset_id")
    validate_identifier(table_id, label="table_id")

    table_ref = f"{project_id}.{dataset_id}.{table_id}"
    dataset_ref = f"{project_id}.{dataset_id}"

    if table_ref in allowed_refs or dataset_ref in allowed_refs:
        return

    raise AccessDeniedError(
        f"'{table_ref}' is not in the allowlisted datasets/tables "
        "(DASHBOARD_ALLOWED_BIGQUERY_REFS)."
    )
