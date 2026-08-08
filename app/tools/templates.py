"""Template registry (working-plan.md sections 15, 19: list_dashboard_templates / get_template)."""
from __future__ import annotations

from pathlib import Path

import yaml

from app.models.template import TemplateDefinition


class TemplateNotFoundError(Exception):
    pass


class TemplateRegistry:
    def __init__(self, templates: dict[str, TemplateDefinition]):
        self._templates = templates

    @classmethod
    def from_yaml(cls, path: str) -> "TemplateRegistry":
        raw = yaml.safe_load(Path(path).read_text()) or {}
        templates = {
            template_id: TemplateDefinition.model_validate({"template_id": template_id, **definition})
            for template_id, definition in raw.items()
        }
        return cls(templates)

    def list_dashboard_templates(self) -> list[TemplateDefinition]:
        return list(self._templates.values())

    def get_template(self, template_id: str) -> TemplateDefinition:
        try:
            return self._templates[template_id]
        except KeyError as exc:
            raise TemplateNotFoundError(f"Unknown template_id '{template_id}'") from exc
