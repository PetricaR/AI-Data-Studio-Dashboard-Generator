from urllib.parse import parse_qs, urlparse

from app.tools.linking_api import BigQueryTableDataSource, build_looker_studio_link


def test_build_looker_studio_link_contains_template_and_bigquery_source(executive_template):
    datasource = BigQueryTableDataSource(
        project_id="my-project", dataset_id="sales", table_id="transactions", datasource_name="Sales Data"
    )

    url = build_looker_studio_link(executive_template, datasource, report_name="AI Sales Dashboard")

    parsed = urlparse(url)
    assert parsed.scheme == "https"
    assert parsed.netloc == "lookerstudio.google.com"
    assert parsed.path == "/reporting/create"

    params = parse_qs(parsed.query)
    assert params["c.reportId"] == ["b9beea92-3fdc-45e9-98a8-d29b9c42f3bc"]
    assert params["c.pageId"] == ["TlJ0C"]
    assert params["r.reportName"] == ["AI Sales Dashboard"]
    assert params["ds.ds0.connector"] == ["bigQuery"]
    assert params["ds.ds0.projectId"] == ["my-project"]
    assert params["ds.ds0.datasetId"] == ["sales"]
    assert params["ds.ds0.tableId"] == ["transactions"]
    assert params["ds.ds0.type"] == ["TABLE"]


def test_build_looker_studio_link_omits_page_id_when_not_set(executive_template):
    template = executive_template.model_copy(update={"default_page_id": None})
    datasource = BigQueryTableDataSource(
        project_id="my-project", dataset_id="sales", table_id="transactions", datasource_name="Sales Data"
    )

    url = build_looker_studio_link(template, datasource, report_name="AI Sales Dashboard")

    params = parse_qs(urlparse(url).query)
    assert "c.pageId" not in params
