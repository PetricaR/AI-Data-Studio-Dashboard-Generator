#!/usr/bin/env bash
# Interactive CLI for the AI Dashboard Generator.
#
# Starts the FastAPI server if it's not already running, then lets you type
# natural-language dashboard requests and see the generated DashboardSpec,
# validation result, and Looker Studio link (if any) for each one.
#
# Usage:
#   ./scripts/run_agent.sh
#   DASHBOARD_TEST_PROJECT_ID=my-project DASHBOARD_TEST_DATASET_ID=sales \
#     DASHBOARD_TEST_TABLE_ID=transactions ./scripts/run_agent.sh
#
# Each request makes a real, billed Gemini call plus a real BigQuery
# INFORMATION_SCHEMA query — there is no offline/mock mode here (use
# `pytest -q` for that). Requires `gcloud auth application-default login`
# to have been run, and .env configured (see .env.example).

set -euo pipefail
cd "$(dirname "$0")/.."

PROJECT_ID="${DASHBOARD_TEST_PROJECT_ID:-gcp-evolve-energy}"
DATASET_ID="${DASHBOARD_TEST_DATASET_ID:-raw_entsoe}"
TABLE_ID="${DASHBOARD_TEST_TABLE_ID:-v_raw_entsoe_joined}"
PORT="${DASHBOARD_TEST_PORT:-8099}"
BASE_URL="http://127.0.0.1:${PORT}"

if [ ! -d .venv ]; then
  echo "Nu găsesc .venv în $(pwd)."
  echo "Rulează întâi: python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
  exit 1
fi
if [ ! -f .env ]; then
  echo "Nu găsesc .env. Copiază .env.example -> .env și completează valorile tale."
  exit 1
fi

# shellcheck disable=SC1091
source .venv/bin/activate

SERVER_STARTED_BY_SCRIPT=0
if ! curl -s -o /dev/null "${BASE_URL}/healthz"; then
  echo "Pornesc serverul pe portul ${PORT}..."
  uvicorn app.main:app --host 127.0.0.1 --port "${PORT}" > /tmp/dashboard_agent.log 2>&1 &
  SERVER_STARTED_BY_SCRIPT=1
  for _ in $(seq 1 20); do
    curl -s -o /dev/null "${BASE_URL}/healthz" && break
    sleep 0.5
  done
  if ! curl -s -o /dev/null "${BASE_URL}/healthz"; then
    echo "Serverul nu a pornit. Vezi /tmp/dashboard_agent.log pentru detalii."
    exit 1
  fi
fi

cleanup() {
  if [ "$SERVER_STARTED_BY_SCRIPT" = "1" ]; then
    echo ""
    echo "Opresc serverul..."
    pkill -f "uvicorn app.main:app --host 127.0.0.1 --port ${PORT}" 2>/dev/null || true
  fi
}
trap cleanup EXIT

echo ""
echo "Dataset curent: ${PROJECT_ID}.${DATASET_ID}.${TABLE_ID}"
echo "(schimbă cu variabilele DASHBOARD_TEST_PROJECT_ID / _DATASET_ID / _TABLE_ID)"
echo "Scrie ce vrei ca dashboard, în engleză sau română. 'exit' sau Ctrl+D pentru ieșire."
echo ""

while true; do
  if ! read -e -r -p "> " prompt; then
    break
  fi
  [ -z "$prompt" ] && continue
  if [ "$prompt" = "exit" ] || [ "$prompt" = "quit" ]; then
    break
  fi

  body=$(PROMPT="$prompt" PROJECT_ID="$PROJECT_ID" DATASET_ID="$DATASET_ID" TABLE_ID="$TABLE_ID" python3 -c "
import json, os
print(json.dumps({
    'prompt': os.environ['PROMPT'],
    'project_id': os.environ['PROJECT_ID'],
    'dataset_id': os.environ['DATASET_ID'],
    'table_id': os.environ['TABLE_ID'],
}))
")

  curl -s -X POST "${BASE_URL}/generate-dashboard" \
    -H "Content-Type: application/json" \
    -d "$body" | python3 -c "
import json, sys

r = json.load(sys.stdin)
print()
print('status:', r.get('status'))
print('template:', r.get('template'))

v = r.get('validation') or {}
print('valid:', v.get('valid'))
for e in v.get('errors', []):
    print('  eroare:', e.get('code'), '-', e.get('message'))
for w in v.get('warnings', []):
    print('  avertisment:', w.get('code'), '-', w.get('message'))

spec = r.get('dashboard_spec')
if spec:
    print()
    print('titlu:', spec['dashboard']['title'], '| tip:', spec['dashboard']['type'])
    for page in spec['pages']:
        print(f\"  pagina: {page['name']}\")
        for c in page['components']:
            metric = c.get('metric') or c.get('metrics')
            dim = c.get('dimension')
            print(f\"    - [{c['type']}] {c['title']}: metric={metric} dimension={dim}\")

url = r.get('looker_studio_url')
if url:
    print()
    print('URL:', url)
print()
"
done

echo "La revedere."
