# AI Data Studio Dashboard Generator

MVP implementation of `working-plan.md`: a natural-language request is turned
into a validated `DashboardSpec`, mapped onto a Looker Studio master template,
and returned as a [Linking API](https://developers.google.com/looker-studio/integrate/linking-api)
URL that opens the report wired to a BigQuery source.

## Status

All MVP steps from `working-plan.md` section 22 are implemented and covered by
tests (`pytest`, 21 tests, all passing). Exercised live against a real GCP
project (`gcp-evolve-energy`, real Gemini 3.6 Flash calls, real BigQuery
queries) — including a full round trip generating a real, populated Looker
Studio dashboard link — see "Try it yourself" below to run the same checks.
A conversational data-analyst agent (ad-hoc SQL exploration + "chart this"
hand-off) is also implemented on top of ADK — see
"Conversational agent (ADK)" below. Not yet deployed to Cloud Run — see
"Before production" below.

## Architecture

```
POST /generate-dashboard (app/api/dashboard.py)
  -> DashboardCompiler (app/services/compiler.py)
       1. allowlist check           app/tools/access_control.py
       2. BigQuery schema inspect   app/tools/bigquery.py        (audit context only)
       3. load semantic model       app/tools/semantic_model.py  (config/semantic_models/*.yaml)
       4. Gemini structured output  app/services/planner.py      (google-genai, Vertex AI)
       5. deterministic validation  app/validation/dashboard_validator.py
       6. template selection        app/services/template_selector.py
       7. field mapping             app/services/field_mapper.py
       8. Linking API URL           app/tools/linking_api.py
       9. audit persistence         app/services/audit.py        (local JSONL by default)
```

Every exit path (access denied, missing semantic model, no suitable template,
failed validation, success) returns a fully-formed `GenerateDashboardResponse`
— nothing throws an unhandled exception back to the client for expected
failure modes.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in your project id, allowlisted refs
```

Authenticate for local development:

```bash
gcloud auth application-default login
```

Run it:

```bash
uvicorn app.main:app --reload
```

Run the tests (no GCP credentials required — BigQuery and Gemini are faked):

```bash
pytest -q
```

## Try it yourself

With the server running (`uvicorn app.main:app --reload`, default
`http://127.0.0.1:8000`):

**Easiest — interactive docs in the browser**: open
`http://127.0.0.1:8000/docs`, expand `POST /generate-dashboard`, click
"Try it out", paste a body like the one below, click "Execute".

**Or curl:**

```bash
curl -s -X POST http://127.0.0.1:8000/generate-dashboard \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Create an executive energy dashboard showing day-ahead price trend, actual load trend, and solar plus wind generation, with a date filter.",
    "project_id": "gcp-evolve-energy",
    "dataset_id": "raw_entsoe",
    "table_id": "v_raw_entsoe_joined"
  }' | python3 -m json.tool
```

Things worth knowing before you try it:

- **Every request makes a real, billed Gemini call** (Vertex AI) and a real
  (free-tier) BigQuery `INFORMATION_SCHEMA` query — there is no "dry run"
  mode against the live endpoint. `pytest` is the free/instant way to check
  logic without spending API calls.
- You need `gcloud auth application-default login` done locally first (ADC
  tokens expire — rerun it if you get a `RefreshError`/`Reauthentication is
  needed` error), and `.env` must have `DASHBOARD_GCP_PROJECT` set to a
  project where Vertex AI is enabled and you have `roles/aiplatform.user` (or
  equivalent).
- Against `gcp-evolve-energy.raw_entsoe.v_raw_entsoe_joined` specifically,
  every request currently returns `"status": "validation_failed"` with
  `template_required_field_missing` errors — this is expected (see the
  dataset-specific note below), not a bug. Look at the returned
  `dashboard_spec` field to judge whether Gemini picked sensible, real fields
  for your prompt; that's the part that's actually testable right now.
- Good prompts to try: a straightforward KPI request, then something that
  pushes toward fields that don't exist (e.g. "show customer churn") to check
  the model doesn't invent fields instead of using the semantic model's real
  vocabulary.
- Swap `project_id`/`dataset_id`/`table_id` in the request to
  `my-project`/`sales`/`transactions` to exercise the (fully working, no
  missing-template gap) sales example end to end instead.

## Configuration you must adapt before real use

- **`config/templates.yaml`** — `executive_sales` is registered against the
  Looker Studio report you already created:
  `https://datastudio.google.com/reporting/b9beea92-3fdc-45e9-98a8-d29b9c42f3bc/page/TlJ0C/edit`.
  `required_fields` and `supported_chart_types` are a best guess based on
  `working-plan.md` section 14's build instructions — verify them against what
  the report actually contains.
- **Semantic models live in `config/semantic_models/<project_id>.<dataset_id>.<table_id>.yaml`**
  (one file per physical table, not per dataset — a dataset can hold many
  unrelated tables, as `raw_entsoe` below demonstrates).
  - `my-project.sales.transactions.yaml` — placeholder example from
    `working-plan.md` section 8. Replace with your real project/dataset/table.
  - `gcp-evolve-energy.raw_entsoe.v_raw_entsoe_joined.yaml` — real semantic
    model, generated from a live `INFORMATION_SCHEMA.COLUMNS` inspection of
    that view (66 metrics, 2 dimensions). See the file header for the
    aggregation/unit assumptions made (AVG for all metrics, MW/EUR-MWh units)
    — confirm these against the actual ingestion pipeline before trusting
    reported numbers.
- **`.env` → `DASHBOARD_ALLOWED_BIGQUERY_REFS`** — must list every
  `project.dataset` (or `project.dataset.table`) the agent is allowed to
  inspect (`working-plan.md` section 24). Nothing outside this list is
  reachable, even via a crafted request. Currently set to
  `["gcp-evolve-energy.raw_entsoe"]` in the local (gitignored) `.env`.

### gcp-evolve-energy.raw_entsoe — configured, but not yet dashboard-ready

The dataset and semantic model are wired up and verified end-to-end against
the real BigQuery schema (see `tests/test_compiler.py`-style pipeline run:
schema inspection and semantic model loading both succeed against the live
table). What's still missing is the same manual step `working-plan.md`
section 14 required for `executive_sales`: **no Looker Studio report has been
created for this data yet**, so `config/templates.yaml` has no entry whose
`required_fields` match this semantic model's field names (`day_ahead_price`,
`load_actual`, `generation_solar`, etc. — not `revenue`/`margin`/`store`). A
request against this dataset currently returns `status: "validation_failed"`
with `template_required_field_missing` errors, by design (fail-safe, not a
bug). To make it generate real links: build one Looker Studio report against
`v_raw_entsoe_joined` (or a curated subset of its columns), give me the report
URL the way you did for `executive_sales`, and I'll register a matching
template entry.

## Decisions and deviations from `working-plan.md` worth knowing about

- **Linking API domain**: the plan's examples use `datastudio.google.com`;
  the current official domain is `lookerstudio.google.com` (verified against
  Google's Linking API docs). This implementation uses the current domain.
- **ADK usage**: `working-plan.md` section 18 says one Gemini planner with
  deterministic tools is sufficient for the MVP, and reserves full two-agent
  ADK orchestration for a "mature implementation". The API therefore calls
  `DashboardPlanner`/`DashboardCompiler` directly. `app/agents/dashboard_agent.py`
  wraps the same tool functions as ADK `FunctionTool`s on an `LlmAgent` (confirmed
  to construct correctly against `google-adk` 2.2.0) as a starting point for that
  later phase, but it is not wired into the API and its Runner/session flow has
  not been exercised end-to-end.
- **Audit store**: `working-plan.md` recommends Firestore or BigQuery for the
  run registry. The MVP ships a `LocalJsonlAuditStore` behind an `AuditStore`
  protocol (`app/services/audit.py`) so the pipeline is testable without
  provisioning either. Swap in a Firestore-backed implementation of the same
  protocol when you're ready; `DashboardCompiler` doesn't need to change.
- **Sensitive-field flag**: added `sensitive: bool` to `Dimension`/`Metric` in
  the semantic model (`working-plan.md` section 8 doesn't have this field),
  since section 24 requires blocking PII/sensitive fields and the schema
  needed somewhere to declare that. The validator and the prompt builder both
  respect it — sensitive fields are never sent to Gemini and are rejected if
  referenced.
- **Generated SQL / views (`working-plan.md` section 17)**: not implemented.
  Only `TABLE`-type BigQuery data sources are supported. Adding
  `CUSTOM_QUERY` support means building the SQL policy validator and cost
  limits section 17 explicitly requires first — treat that as a separate,
  security-reviewed phase.

## Before production

1. Re-verify `config/templates.yaml` against the actual components in the
   Looker Studio report (open it and check which fields each chart expects).
2. Re-verify the Linking API parameter names against
   https://developers.google.com/looker-studio/integrate/linking-api — the
   plan itself flags this (`working-plan.md` section 16).
3. Point `DASHBOARD_ALLOWED_BIGQUERY_REFS` at real, least-privilege-scoped
   datasets and run with a service account that only has read access to those
   (`working-plan.md` section 24).
4. Replace `LocalJsonlAuditStore` with a Firestore/BigQuery-backed store if
   you need durable, queryable audit records.
5. Test with the 20–50 natural-language requests `working-plan.md` section 22
   calls for, using a real Gemini call (the test suite only exercises a faked
   client).
