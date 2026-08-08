AI Data Studio Dashboard Generator
Implementation Specification for Claude-Code

Gemini + BigQuery + Looker Studio/Data Studio + ADK + Cloud Run

1. Document Purpose

This document defines an implementation-ready architecture for an AI dashboard generator. A user provides a natural-language dashboard request; Gemini analyzes the request together with BigQuery metadata/semantic definitions; the system produces a validated dashboard specification, maps it to a reusable Looker Studio/Data Studio template, and generates a Linking API URL that creates/configures a report using BigQuery as the data source.

2. Critical Architecture Decision

Do NOT ask Gemini to invent or manipulate an undocumented internal Looker Studio report JSON format. The system must use its own stable Dashboard Specification JSON as the contract between the LLM and the dashboard compiler. Looker Studio templates and the official Linking API are the integration boundary.

For the MVP, do not depend on having a large template library. Create one generic master report manually, use its report ID as the initial template, and expand to 3–10 templates later.

3. Target User Experience

Example: the user enters: "Create an executive sales dashboard showing revenue, margin, growth, performance by store and category, with a date filter."

Expected flow:

Receive the natural-language request.

Inspect the selected BigQuery dataset/table(s).

Load the semantic model describing valid metrics and dimensions.

Use Gemini structured output to create a Dashboard Specification.

Validate every metric, dimension, aggregation and chart type.

Select the most appropriate Looker Studio/Data Studio template.

Create a semantic field mapping from the template to the actual BigQuery fields.

Generate a Linking API URL configured for the BigQuery data source.

Return the URL to the user and optionally persist the generated specification and audit metadata.

4. Reference Architecture

Frontend → Cloud Run API → ADK orchestration → BigQuery metadata tools + semantic layer → Gemini Dashboard Planner → Validator → Template Registry → Linking API URL → Looker Studio/Data Studio → BigQuery

5. Recommended GCP Stack

Python 3.12+

FastAPI for the HTTP API

Google ADK for agent/tool orchestration

Gemini through Vertex AI / Google GenAI SDK

BigQuery for source data and metadata

Cloud Run for deployment

Secret Manager for secrets where required

Firestore or BigQuery for template/spec registry and audit records

Looker Studio/Data Studio Linking API for report creation/configuration

6. Core Components

API Layer: POST /generate-dashboard; accepts user request, project/dataset/table context and optional template preference.

Schema Inspector: Reads BigQuery INFORMATION_SCHEMA.COLUMNS and optionally table metadata/statistics.

Semantic Layer: Defines business meaning, valid dimensions, measures, aggregation rules, aliases and optional security classifications.

Dashboard Planner: Gemini structured-output call that converts user intent + semantic model into Dashboard Specification JSON.

Validator: Deterministic validation. Gemini output must never be trusted without validation.

Template Registry: Stores template IDs, template names, required semantic fields, chart capabilities and descriptions.

Template Selector: Selects an appropriate master template based on dashboard intent and required fields.

Field Mapper: Maps semantic fields such as revenue/store/category/date to physical BigQuery fields.

Linking URL Builder: Builds the official Looker Studio/Data Studio create URL with the selected report template and BigQuery source.

Persistence/Audit: Stores prompt, spec, template, mappings, timestamps, validation results and generated URL.

7. BigQuery Metadata Inspection

Use INFORMATION_SCHEMA.COLUMNS to discover physical schema.

Example SQL:

SELECT table_name, column_name, data_type, is_nullable, is_partitioning_column FROM `PROJECT.DATASET.INFORMATION_SCHEMA.COLUMNS` WHERE table_name = 'TABLE' ORDER BY ordinal_position;

8. Semantic Layer

Do not expose raw schema alone to Gemini. Convert physical fields into a controlled semantic model.

{
  "dimensions": {
    "date": {
      "field": "transaction_date",
      "type": "DATE",
      "role": "time_dimension"
    },
    "store": {
      "field": "store_name",
      "type": "STRING",
      "role": "location_dimension"
    },
    "category": {
      "field": "category_name",
      "type": "STRING",
      "role": "product_dimension"
    }
  },
  "metrics": {
    "revenue": {
      "field": "sales_amount",
      "type": "NUMERIC",
      "aggregation": "SUM",
      "business_name": "Revenue"
    },
    "margin": {
      "field": "gross_margin",
      "type": "NUMERIC",
      "aggregation": "SUM",
      "business_name": "Gross Margin"
    }
  }
}

9. Dashboard Specification Contract

This is the application's canonical JSON. It is NOT an internal Looker Studio JSON format.

{
  "dashboard": {
    "title": "Sales Performance",
    "type": "executive"
  },
  "template": "executive_sales",
  "pages": [
    {
      "name": "Executive Overview",
      "components": [
        {
          "type": "scorecard",
          "title": "Revenue",
          "metric": "revenue"
        },
        {
          "type": "scorecard",
          "title": "Gross Margin",
          "metric": "margin"
        },
        {
          "type": "time_series",
          "title": "Revenue Trend",
          "dimension": "date",
          "metric": "revenue"
        },
        {
          "type": "bar_chart",
          "title": "Revenue by Category",
          "dimension": "category",
          "metric": "revenue"
        }
      ]
    }
  ],
  "filters": [
    {
      "type": "date_range",
      "field": "date"
    },
    {
      "type": "dropdown",
      "field": "store"
    }
  ]
}

10. Gemini Structured Output

Use Gemini response schema / JSON structured output. The model must be instructed to use only fields present in the supplied semantic model, never invent metrics, and respect chart capability constraints.

Illustrative Python:

from google import genai
from google.genai.types import GenerateContentConfig

client = genai.Client(
    vertexai=True,
    project="MY_PROJECT",
    location="europe-west4",
)

response = client.models.generate_content(
    model="GEMINI_MODEL",
    contents=prompt,
    config=GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=response_schema,
        temperature=0,
    ),
)

dashboard_spec = response.parsed

11. Prompt Contract for Gemini

System prompt should establish Gemini as a BI/dashboard architect. Inputs must include: user request, semantic model, available template summaries, supported chart types and hard rules.

Mandatory rules: only use semantic fields; do not invent data; prefer scorecards for KPIs; use time-series for temporal trends; bar charts for category comparison; limit visualizations per page; reject impossible requests instead of hallucinating fields.

12. Deterministic Validator

Validate after every Gemini call. Recommended checks:

Every referenced metric exists.

Every referenced dimension exists.

Physical field exists in the semantic model.

Aggregation is allowed for the metric.

Chart type supports the selected dimension/metric combination.

Maximum number of components per page is respected.

Required template semantic fields are available.

No unauthorized/PII fields are introduced.

Filters reference valid dimensions.

No arbitrary SQL is executed without policy validation.

13. Template Strategy

Initially create one generic report manually in Looker Studio/Data Studio. It becomes the first master template. Later create three master templates: Executive Sales, Analytical, and Customer Analytics.

Executive Sales: KPI scorecards, revenue/margin trend, category performance, store ranking.

Analytical: filters, trends, category/store breakdowns, detailed table.

Customer Analytics: customers, frequency, basket, segments, cohorts and customer detail.

Public/community gallery reports can be used as design inspiration, but production templates should be owned and controlled by the application.

14. How to Create the First Template

Open Looker Studio/Data Studio and create a new report.

Connect a representative BigQuery table.

Create a generic executive dashboard with 3–4 scorecards, one time series, one bar chart, a table and filters.

Save the report.

Extract the report ID from its URL.

Register that ID in the application's template registry.

Document the semantic fields expected by each component.

15. Template Registry

{
  "executive_sales": {
    "report_id": "LOOKER_STUDIO_REPORT_ID",
    "description": "Executive sales dashboard",
    "required_fields": [
      "date",
      "revenue",
      "margin",
      "category",
      "store"
    ]
  }
}

16. Linking API URL Generation

Use the official Data Studio/Looker Studio Linking API create URL. The URL can specify the report template and BigQuery data source parameters.

from urllib.parse import urlencode

params = {
    "c.reportId": TEMPLATE_ID,
    "r.reportName": "AI Sales Dashboard",
    "ds.ds0.connector": "bigQuery",
    "ds.ds0.datasourceName": "Sales Data",
    "ds.ds0.projectId": "MY_PROJECT",
    "ds.ds0.type": "TABLE",
    "ds.ds0.datasetId": "sales",
    "ds.ds0.tableId": "transactions",
}

url = (
    "https://datastudio.google.com/reporting/create?"
    + urlencode(params)
)

The implementation must verify current Linking API parameter names against Google's current documentation before production.

17. Alternative Data Source Strategy: Generated SQL / Views

For more complex dashboards, the system may generate validated SQL or create/use a BigQuery view, then connect Looker Studio to that prepared source. This separates analytical computation from visualization.

Example conceptual flow: User request → Gemini analysis → validated SQL → BigQuery view/query → Looker Studio.

Never allow arbitrary model-generated SQL to execute against production without a SQL policy/validator, cost limits and IAM restrictions.

18. Two-Agent Design

Recommended for a mature implementation:

Agent 1 — Data Analyst: understands the request, inspects schema, selects metrics/dimensions, optionally prepares validated SQL.

Agent 2 — Dashboard Designer: converts the semantic model and user intent into Dashboard Specification and selects a template.

For the MVP, one Gemini planner with deterministic tools is sufficient.

19. ADK Tool Design

get_bigquery_schema(project, dataset, table)

get_semantic_model(project, dataset)

list_dashboard_templates()

get_template(template_id)

validate_dashboard_spec(spec, semantic_model)

map_semantic_fields(spec, semantic_model)

build_looker_studio_link(template_id, datasource_config)

persist_dashboard_run(run_metadata)

20. Suggested Repository Structure

ai-dashboard-generator/
├── app/
│   ├── main.py
│   ├── api/
│   │   └── dashboard.py
│   ├── agents/
│   │   ├── dashboard_agent.py
│   │   └── prompts.py
│   ├── tools/
│   │   ├── bigquery.py
│   │   ├── semantic_model.py
│   │   ├── templates.py
│   │   └── linking_api.py
│   ├── models/
│   │   ├── dashboard_spec.py
│   │   └── semantic_model.py
│   ├── validation/
│   │   └── dashboard_validator.py
│   └── services/
│       ├── planner.py
│       └── compiler.py
├── config/
│   └── templates.yaml
├── tests/
│   ├── test_validator.py
│   ├── test_planner.py
│   └── test_linking_url.py
├── Dockerfile
├── requirements.txt
└── README.md

21. API Contract

POST /generate-dashboard

{
  "prompt": "Create an executive sales dashboard showing revenue, margin and growth by store and category.",
  "project_id": "my-project",
  "dataset_id": "sales",
  "table_id": "transactions",
  "template_preference": null
}

{
  "status": "success",
  "template": "executive_sales",
  "dashboard_spec": {},
  "field_mapping": {},
  "looker_studio_url": "https://datastudio.google.com/...",
  "validation": {
    "valid": true,
    "warnings": []
  }
}

22. MVP Implementation Plan

Create one representative BigQuery table or view.

Implement schema inspector.

Create a minimal semantic model.

Create one manual Executive Sales Looker Studio report.

Register its report ID.

Implement Dashboard Specification Pydantic models.

Implement Gemini structured output.

Implement deterministic validator.

Implement semantic field mapper.

Implement Linking API URL builder.

Expose POST /generate-dashboard.

Deploy to Cloud Run.

Test with 20–50 natural-language dashboard requests.

Add more templates only after validating the MVP.

23. Acceptance Criteria

A user can submit a natural-language dashboard request.

The system discovers the available BigQuery schema.

The LLM never references a field outside the semantic model.

The generated JSON always conforms to the Dashboard Specification schema.

Invalid dashboard specs are rejected before report generation.

At least one master template can be selected automatically.

The generated Linking API URL contains the correct template and BigQuery source parameters.

The resulting Looker Studio report opens with the intended BigQuery source.

Every generation run is auditable.

The system fails safely when required semantic fields are missing.

24. Security and Governance

Use least-privilege IAM for BigQuery.

Separate development and production projects/datasets.

Never expose service-account credentials to the frontend.

Do not let the LLM choose arbitrary GCP projects or tables without authorization checks.

Maintain an allowlist of datasets/tables the agent may inspect.

Apply query cost/time limits.

Classify and block sensitive fields from dashboard generation where required.

Log prompts/specifications carefully and avoid persisting sensitive data unnecessarily.

25. Important Product Decision

For the first version, do not attempt to generate every possible Looker Studio chart/layout dynamically. Use a small set of high-quality master templates and let Gemini perform intent understanding, semantic mapping and template selection. This is significantly more reliable than attempting to reverse-engineer undocumented report internals.

A later phase can introduce a proprietary dashboard renderer if true 100% generative layout is required. The Dashboard Specification created in this design can remain the stable contract, making such a migration possible.

26. Codex Implementation Instructions

Codex should implement this as a production-oriented MVP, not as a mock. Start with the repository structure above, define Pydantic models for SemanticModel, DashboardSpec, TemplateDefinition and ValidationResult, then implement the BigQuery schema tool, Gemini planner, validator, template registry and Linking API URL builder. Use dependency injection for GCP clients so tests can mock BigQuery and Gemini.

Do not hard-code customer-specific field names in the planner. Keep business semantics in the semantic layer. Do not create undocumented Looker Studio API calls. If a requested capability cannot be performed through the official integration, return a clear limitation and keep the spec available for future renderer support.

27. References to Verify During Implementation

Google Looker Studio / Data Studio Linking API documentation

Google Looker Studio report template documentation

Google BigQuery INFORMATION_SCHEMA documentation

Vertex AI / Gemini structured output documentation

Google ADK documentation

AI Data Studio Dashboard Generator — Implementation Specification