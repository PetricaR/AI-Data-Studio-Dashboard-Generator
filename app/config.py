"""Application settings, loaded from environment variables / .env.

See working-plan.md section 24: allowlisted datasets, least-privilege access,
no hard-coded customer-specific values in code.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Anchor default paths to the repo root rather than the process's current
# working directory. CWD varies by entry point (uvicorn from the repo root,
# pytest from the repo root, but `adk web`/`adk run` from wherever the user
# happens to be — e.g. inside adk_agents/ — which broke CWD-relative
# defaults like "config/templates.yaml" with a FileNotFoundError).
_PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DASHBOARD_", env_file=str(_PROJECT_ROOT / ".env"), extra="ignore"
    )

    gcp_project: str = Field(description="Default GCP project used for Vertex AI calls")
    gcp_location: str = "global"
    gemini_model: str = "gemini-3.6-flash"

    # BigQuery access control (working-plan.md section 24).
    allowed_bigquery_refs: list[str] = Field(
        default_factory=list,
        description="Allowlisted 'project.dataset.table' or 'project.dataset' refs the agent may inspect.",
    )

    templates_config_path: str = str(_PROJECT_ROOT / "config" / "templates.yaml")
    semantic_models_dir: str = str(_PROJECT_ROOT / "config" / "semantic_models")
    audit_log_path: str = str(_PROJECT_ROOT / "data" / "audit_log.jsonl")

    max_components_per_page_default: int = 8

    # Ad-hoc SQL tool safety rails (working-plan.md section 17: cost limits
    # required before allowing any generated SQL to run).
    max_query_bytes_billed: int = 1_073_741_824  # 1 GiB
    max_query_result_rows: int = 1000

    @field_validator("templates_config_path", "semantic_models_dir", "audit_log_path")
    @classmethod
    def _resolve_relative_to_project_root(cls, value: str) -> str:
        # A relative value here (whether the default above or one set in
        # .env, which always wins over the Python default) must not depend
        # on the process's CWD — resolve it against the repo root instead.
        path = Path(value)
        return str(path if path.is_absolute() else _PROJECT_ROOT / path)


@lru_cache
def get_settings() -> Settings:
    return Settings()
