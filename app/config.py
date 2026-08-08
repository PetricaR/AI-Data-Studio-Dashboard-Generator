"""Application settings, loaded from environment variables / .env.

See working-plan.md section 24: allowlisted datasets, least-privilege access,
no hard-coded customer-specific values in code.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DASHBOARD_", env_file=".env", extra="ignore")

    gcp_project: str = Field(description="Default GCP project used for Vertex AI calls")
    gcp_location: str = "global"
    gemini_model: str = "gemini-3.6-flash"

    # BigQuery access control (working-plan.md section 24).
    allowed_bigquery_refs: list[str] = Field(
        default_factory=list,
        description="Allowlisted 'project.dataset.table' or 'project.dataset' refs the agent may inspect.",
    )

    templates_config_path: str = "config/templates.yaml"
    semantic_models_dir: str = "config/semantic_models"
    audit_log_path: str = "data/audit_log.jsonl"

    max_components_per_page_default: int = 8

    # Ad-hoc SQL tool safety rails (working-plan.md section 17: cost limits
    # required before allowing any generated SQL to run).
    max_query_bytes_billed: int = 1_073_741_824  # 1 GiB
    max_query_result_rows: int = 1000


@lru_cache
def get_settings() -> Settings:
    return Settings()
