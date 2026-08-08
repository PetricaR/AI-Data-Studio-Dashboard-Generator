import pytest
from types import SimpleNamespace

from app.tools.access_control import AccessDeniedError
from app.tools.query import NonSelectQueryError, QueryTooExpensiveError, run_sql_query

_ALLOWED_REFS = ["gcp-evolve-energy.raw_entsoe"]


def _table_ref(project, dataset_id, table_id):
    return SimpleNamespace(project=project, dataset_id=dataset_id, table_id=table_id)


class _FakeRow:
    def __init__(self, data: dict):
        self._data = data

    def items(self):
        return self._data.items()


class _FakeResultIterator:
    def __init__(self, rows: list[dict]):
        self._rows = [_FakeRow(r) for r in rows]

    def __iter__(self):
        return iter(self._rows)


class _FakeQueryJob:
    def __init__(self, *, statement_type="SELECT", referenced_tables=None, total_bytes_processed=1000, rows=None):
        self.statement_type = statement_type
        self.referenced_tables = referenced_tables or []
        self.total_bytes_processed = total_bytes_processed
        self._rows = rows or []

    def result(self):
        return _FakeResultIterator(self._rows)


class _FakeBigQueryClient:
    """Returns a dry-run job on the first call, a real-run job on the second."""

    def __init__(self, dry_run_job: _FakeQueryJob, real_run_job: _FakeQueryJob | None = None):
        self._dry_run_job = dry_run_job
        self._real_run_job = real_run_job
        self.calls: list[dict] = []

    def query(self, query, job_config=None):
        self.calls.append({"query": query, "job_config": job_config})
        if getattr(job_config, "dry_run", False):
            return self._dry_run_job
        return self._real_run_job


def test_happy_path_returns_capped_rows():
    dry_job = _FakeQueryJob(
        referenced_tables=[_table_ref("gcp-evolve-energy", "raw_entsoe", "load")],
        total_bytes_processed=500,
    )
    real_job = _FakeQueryJob(
        total_bytes_processed=500,
        rows=[{"date": "2026-01-01", "load_actual_load": 5000.0}],
    )
    client = _FakeBigQueryClient(dry_job, real_job)

    result = run_sql_query(
        client,
        "SELECT date, load_actual_load FROM load LIMIT 1",
        allowed_refs=_ALLOWED_REFS,
        max_bytes_billed=1_000_000,
        max_result_rows=1000,
    )

    assert result["row_count"] == 1
    assert result["rows"][0]["load_actual_load"] == 5000.0
    assert result["truncated"] is False
    assert len(client.calls) == 2  # dry run, then real run


def test_non_select_is_rejected():
    dry_job = _FakeQueryJob(statement_type="DELETE")
    client = _FakeBigQueryClient(dry_job)

    with pytest.raises(NonSelectQueryError):
        run_sql_query(
            client,
            "DELETE FROM load WHERE true",
            allowed_refs=_ALLOWED_REFS,
            max_bytes_billed=1_000_000,
            max_result_rows=1000,
        )
    assert len(client.calls) == 1  # never executed for real


def test_table_outside_allowlist_is_rejected():
    dry_job = _FakeQueryJob(
        referenced_tables=[_table_ref("some-other-project", "other_dataset", "secrets")],
    )
    client = _FakeBigQueryClient(dry_job)

    with pytest.raises(AccessDeniedError):
        run_sql_query(
            client,
            "SELECT * FROM `some-other-project.other_dataset.secrets`",
            allowed_refs=_ALLOWED_REFS,
            max_bytes_billed=1_000_000,
            max_result_rows=1000,
        )
    assert len(client.calls) == 1


def test_query_over_cost_cap_is_rejected():
    dry_job = _FakeQueryJob(
        referenced_tables=[_table_ref("gcp-evolve-energy", "raw_entsoe", "generation")],
        total_bytes_processed=10_000_000,
    )
    client = _FakeBigQueryClient(dry_job)

    with pytest.raises(QueryTooExpensiveError):
        run_sql_query(
            client,
            "SELECT * FROM generation",
            allowed_refs=_ALLOWED_REFS,
            max_bytes_billed=1_000_000,
            max_result_rows=1000,
        )
    assert len(client.calls) == 1


def test_results_are_truncated_at_max_result_rows():
    dry_job = _FakeQueryJob(referenced_tables=[_table_ref("gcp-evolve-energy", "raw_entsoe", "load")])
    real_job = _FakeQueryJob(rows=[{"n": i} for i in range(5)])
    client = _FakeBigQueryClient(dry_job, real_job)

    result = run_sql_query(
        client,
        "SELECT n FROM load",
        allowed_refs=_ALLOWED_REFS,
        max_bytes_billed=1_000_000,
        max_result_rows=2,
    )

    assert result["row_count"] == 2
    assert result["truncated"] is True
