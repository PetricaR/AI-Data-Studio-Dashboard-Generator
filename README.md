# AI Data Studio Dashboard Generator

MVP implementation of `working-plan.md`: a natural-language request is turned
into a validated `DashboardSpec`, mapped onto a Looker Studio master template,
and returned as a [Linking API](https://developers.google.com/looker-studio/integrate/linking-api)
https://www.mymentions.org/blog/looker-studio-api 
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

Or use the interactive REPL, which does the server start/stop for you and
pretty-prints each response — see `scripts/run_agent.sh`:

```bash
./scripts/run_agent.sh
```

Things worth knowing before you try it:

- **Every request makes a real, billed Gemini call** (Vertex AI) and real
  BigQuery queries — there is no "dry run" mode against the live endpoint.
  `pytest` is the free/instant way to check logic without spending API calls.
- You need `gcloud auth application-default login` done locally first (ADC
  tokens expire — rerun it if you get a `RefreshError`/`Reauthentication is
  needed` error), and `.env` must have `DASHBOARD_GCP_PROJECT` set to a
  project where Vertex AI is enabled and you have `roles/aiplatform.user` (or
  equivalent).
- Against `gcp-evolve-energy.raw_entsoe.v_raw_entsoe_joined`, requests now
  return `"status": "success"` with a real, populated `looker_studio_url`
  (the `energy_overview` template's report has real charts built against this
  table — see the dataset-specific note below for what's actually in it).
- Good prompts to try: a straightforward KPI request, then something that
  pushes toward fields that don't exist (e.g. "show customer churn") to check
  the model doesn't invent fields instead of using the semantic model's real
  vocabulary.
- Swap `project_id`/`dataset_id`/`table_id` in the request to
  `my-project`/`sales`/`transactions` to exercise the sales example instead
  (its Looker Studio report is still an empty placeholder, so expect
  `validation_failed` there — see the `templates.yaml` note below).

## Configuration you must adapt before real use

- **`config/templates.yaml`**:
  - `energy_overview` — registered against the Looker Studio report the user
    built by hand:
    `https://lookerstudio.google.com/reporting/b9beea92-3fdc-45e9-98a8-d29b9c42f3bc/page/TlJ0C/edit`.
    Its charts are actually built against `v_raw_entsoe_joined`'s columns, and
    a real end-to-end run (real Gemini call + real BigQuery + this template)
    has produced a working, populated dashboard — see "Status" above.
  - `executive_sales` was an earlier, mistaken guess (assumed this same report
    was sales-oriented before the user clarified it's for the energy dataset)
    and has been removed. There is currently no template registered for the
    `my-project.sales.transactions` example — its Looker Studio report (if you
    create one) still needs its own `required_fields` entry.
- **Semantic models live in `config/semantic_models/<project_id>.<dataset_id>.<table_id>.yaml`**
  (one file per physical table, not per dataset — a dataset can hold many
  unrelated tables, as `raw_entsoe`'s 19 tables demonstrate).
  - `my-project.sales.transactions.yaml` — placeholder example from
    `working-plan.md` section 8. Replace with your real project/dataset/table.
  - `gcp-evolve-energy.raw_entsoe.v_raw_entsoe_joined.yaml` — real semantic
    model, generated from a live `INFORMATION_SCHEMA.COLUMNS` inspection of
    that view (66 metrics, 2 dimensions). See the file header for the
    aggregation/unit assumptions made (AVG for all metrics, MW/EUR-MWh units)
    — confirm these against the actual ingestion pipeline before trusting
    reported numbers.
  - The other 18 `gcp-evolve-energy.raw_entsoe.<table>.yaml` files — one per
    raw base table in the dataset (17 interval time series keyed on
    `date`+`interval`, plus `outages`, which is event-shaped and keyed on
    `outage_start`/`outage_end` instead). Each was generated the same way,
    from a live `INFORMATION_SCHEMA.COLUMNS` inspection, so the conversational
    agent's `run_sql_query`/`get_semantic_model` tools can also target a raw
    table directly, not just the joined view. Same AVG/units assumptions as
    above; see each file's header for specifics.
- **`.env` → `DASHBOARD_ALLOWED_BIGQUERY_REFS`** — must list every
  `project.dataset` (or `project.dataset.table`) the agent is allowed to
  inspect or query (`working-plan.md` section 24) — this same allowlist also
  gates the ad-hoc `run_sql_query` tool used by the conversational agent
  below. Nothing outside this list is reachable, even via a crafted request.
  Currently set to `["gcp-evolve-energy.raw_entsoe"]` in the local
  (gitignored) `.env`.

## Conversational agent (ADK)

`scripts/run_agent.sh` and `POST /generate-dashboard` are both one-shot: one
natural-language prompt in, one dashboard out. For open-ended exploration —
"run different analyses on BigQuery, then tell it to chart what I found" —
there's a separate conversational agent built on ADK, `adk_agents/data_analyst/`,
exposing `app.agents.dashboard_agent.build_data_analyst_agent()` as `root_agent`.

It has six tools: `get_bigquery_schema`, `get_semantic_model`,
`list_dashboard_templates`, `get_template` (read-only metadata), plus:

- **`run_sql_query`** (`app/tools/query.py`) — read-only, ad-hoc SQL against
  any allowlisted table. Every query is dry-run first (free) and checked
  against three gates before it's ever actually executed: must be a `SELECT`
  (checked via BigQuery's own `statement_type`, not string matching), every
  referenced table must be allowlisted (via BigQuery's own `referenced_tables`
  — note that querying a *view* reports its underlying base tables, not the
  view itself), and estimated cost must be under
  `DASHBOARD_MAX_QUERY_BYTES_BILLED` (default 1 GiB). Results are capped at
  `DASHBOARD_MAX_QUERY_RESULT_ROWS` (default 1000) rows.
- **`generate_dashboard`** — calls the *same* `DashboardCompiler` used by
  `POST /generate-dashboard`. No separate dashboard-generation logic exists;
  this is a second entry point into the one already built and tested.

Run it:

```bash
adk web adk_agents     # browser chat UI at http://127.0.0.1:8000
# or
adk run adk_agents/data_analyst   # terminal chat
```

Two things this needs that `scripts/run_agent.sh` doesn't:

- **A second set of env vars in `.env`**: `adk`'s own model wrapper reads the
  *standard* Google SDK env var names directly (`GOOGLE_GENAI_USE_VERTEXAI`,
  `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION`) — it does not know about our
  `DASHBOARD_*`-prefixed settings, which only our own app code reads. Both are
  already set in `.env` (see the comment there); without the standard names
  `adk web`/`adk run` fails with `"No API key was provided"` even though the
  FastAPI app works fine.
- **Patience** — a single ad-hoc question can take 5-7 sequential Gemini calls
  (explore schema → try a query → notice it returned nothing → adjust → query
  again → answer), each a few seconds, so a real answer can take over a
  minute. This was observed live, not a hypothetical: asking "what was the
  average day-ahead price over the last 7 days" led the agent to notice
  `CURRENT_DATE()` was ahead of the data's actual max date, correct itself to
  use the last 7 *available* days, and answer with real numbers plus a daily
  breakdown — then, on a follow-up "put this into a dashboard", it called
  `generate_dashboard` and returned a working Looker Studio link in the same
  conversation.

## Decisions and deviations from `working-plan.md` worth knowing about

- **Linking API domain**: the plan's examples use `datastudio.google.com`;
  the current official domain is `lookerstudio.google.com` (verified against
  Google's Linking API docs). This implementation uses the current domain.
- **ADK usage**: `working-plan.md` section 18 says one Gemini planner with
  deterministic tools is sufficient for the MVP, and reserves full two-agent
  ADK orchestration for a "mature implementation". `POST /generate-dashboard`
  still calls `DashboardPlanner`/`DashboardCompiler` directly, unchanged. ADK
  is used separately for the conversational agent (`adk_agents/data_analyst/`,
  see "Conversational agent (ADK)" above) — that path *has* been exercised
  end to end live, including a real `adk web` session, real Vertex AI calls,
  real `run_sql_query` executions, and a real `generate_dashboard` hand-off
  producing a working Looker Studio link.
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
- **Generated SQL (`working-plan.md` section 17)**: implemented, but scoped
  narrowly. `run_sql_query` (`app/tools/query.py`) gives the *conversational*
  agent read-only, dry-run-checked, cost-capped, allowlist-checked SQL for
  ad-hoc exploration — section 17's exact requirement ("Never allow arbitrary
  model-generated SQL to execute against production without a SQL
  policy/validator, cost limits and IAM restrictions"). It is not used by
  `POST /generate-dashboard`, and generated dashboards still only support
  `TABLE`-type BigQuery data sources (no `CUSTOM_QUERY` datasource).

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
