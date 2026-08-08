"""Semantic model loader (working-plan.md section 8 / ADK tool: get_semantic_model).

For the MVP, semantic models are hand-authored YAML files under
config/semantic_models/, one per project.dataset.table. Business semantics
live in config, never hard-coded in the planner (working-plan.md section 26).

Keyed by table, not just dataset: a single BigQuery dataset can (and in
practice does, e.g. gcp-evolve-energy.raw_entsoe) hold many tables with
unrelated schemas, so project.dataset alone is not a unique semantic scope.
"""
from __future__ import annotations

from pathlib import Path

import yaml

from app.models.semantic_model import SemanticModel


class SemanticModelNotFoundError(Exception):
    pass


def _config_filename(project_id: str, dataset_id: str, table_id: str) -> str:
    return f"{project_id}.{dataset_id}.{table_id}.yaml"


def get_semantic_model(
    project_id: str, dataset_id: str, table_id: str, *, semantic_models_dir: str
) -> SemanticModel:
    path = Path(semantic_models_dir) / _config_filename(project_id, dataset_id, table_id)
    if not path.is_file():
        raise SemanticModelNotFoundError(
            f"No semantic model registered for '{project_id}.{dataset_id}.{table_id}' "
            f"(expected {path})"
        )
    raw = yaml.safe_load(path.read_text())
    return SemanticModel.model_validate(raw)
