"""FastAPI dependency factories wiring GCP clients into the compiler.

Each factory is cached with lru_cache so clients are constructed once per
process and reused across requests (working-plan.md section 26: dependency
injection for GCP clients so tests can mock BigQuery and Gemini — tests
override these factories via FastAPI's dependency_overrides instead of
patching globals).
"""
from __future__ import annotations

from functools import lru_cache

from app.config import get_settings
from app.services.audit import AuditStore, LocalJsonlAuditStore
from app.services.compiler import DashboardCompiler
from app.services.planner import DashboardPlanner
from app.tools.templates import TemplateRegistry


@lru_cache
def get_bigquery_client():
    from google.cloud import bigquery

    settings = get_settings()
    return bigquery.Client(project=settings.gcp_project)


@lru_cache
def get_genai_client():
    from google import genai

    settings = get_settings()
    return genai.Client(vertexai=True, project=settings.gcp_project, location=settings.gcp_location)


@lru_cache
def get_template_registry() -> TemplateRegistry:
    settings = get_settings()
    return TemplateRegistry.from_yaml(settings.templates_config_path)


@lru_cache
def get_audit_store() -> AuditStore:
    settings = get_settings()
    return LocalJsonlAuditStore(settings.audit_log_path)


@lru_cache
def get_planner() -> DashboardPlanner:
    settings = get_settings()
    return DashboardPlanner(get_genai_client(), settings.gemini_model)


def get_compiler() -> DashboardCompiler:
    settings = get_settings()
    return DashboardCompiler(
        bigquery_client=get_bigquery_client(),
        planner=get_planner(),
        template_registry=get_template_registry(),
        audit_store=get_audit_store(),
        allowed_bigquery_refs=settings.allowed_bigquery_refs,
        semantic_models_dir=settings.semantic_models_dir,
    )
