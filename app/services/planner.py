"""Gemini structured-output dashboard planner (working-plan.md sections 10-11).

The GenAI client is injected (working-plan.md section 26: dependency injection
for GCP clients so tests can mock BigQuery and Gemini).
"""
from __future__ import annotations

from typing import Protocol

from app.agents.prompts import SYSTEM_PROMPT, build_user_prompt
from app.models.dashboard_spec import DashboardSpec
from app.models.semantic_model import SemanticModel
from app.models.template import TemplateDefinition


class GenAIClientProtocol(Protocol):
    """Minimal surface of google.genai.Client this module depends on."""

    models: object


class DashboardPlanner:
    def __init__(self, client: GenAIClientProtocol, model: str):
        self._client = client
        self._model = model

    def plan(
        self,
        user_request: str,
        semantic_model: SemanticModel,
        templates: list[TemplateDefinition],
    ) -> DashboardSpec:
        from google.genai import types  # local import: keeps module importable without the SDK installed

        user_prompt = build_user_prompt(user_request, semantic_model, templates)

        response = self._client.models.generate_content(
            model=self._model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=DashboardSpec,
                temperature=0,
            ),
        )
        return DashboardSpec.model_validate_json(response.text)
