"""Looker Studio Linking API URL builder (working-plan.md sections 16, 26).

Uses the current official domain (lookerstudio.google.com) and the documented
'c.'/'r.'/'ds.' parameter families:
https://developers.google.com/looker-studio/integrate/linking-api

Only BigQuery TABLE-type data sources are supported for the MVP (working-plan.md
section 17 explicitly defers CUSTOM_QUERY / generated-SQL sources to a later,
separately-governed phase).
"""
from __future__ import annotations

from urllib.parse import urlencode

from app.models.template import TemplateDefinition

LINKING_API_BASE_URL = "https://lookerstudio.google.com/reporting/create"


class BigQueryTableDataSource:
    def __init__(self, *, project_id: str, dataset_id: str, table_id: str, datasource_name: str):
        self.project_id = project_id
        self.dataset_id = dataset_id
        self.table_id = table_id
        self.datasource_name = datasource_name


def build_looker_studio_link(
    template: TemplateDefinition,
    datasource: BigQueryTableDataSource,
    *,
    report_name: str,
    datasource_id: str = "ds0",
) -> str:
    params = {
        "c.reportId": template.report_id,
        "r.reportName": report_name,
        f"ds.{datasource_id}.connector": "bigQuery",
        f"ds.{datasource_id}.datasourceName": datasource.datasource_name,
        f"ds.{datasource_id}.projectId": datasource.project_id,
        f"ds.{datasource_id}.type": "TABLE",
        f"ds.{datasource_id}.datasetId": datasource.dataset_id,
        f"ds.{datasource_id}.tableId": datasource.table_id,
    }
    if template.default_page_id:
        params["c.pageId"] = template.default_page_id

    return f"{LINKING_API_BASE_URL}?{urlencode(params)}"
