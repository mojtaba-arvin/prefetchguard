#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "\${BASH_SOURCE[0]}")/../.." && pwd)"
COMPOSE_FILE="$ROOT/deploy/compose/compose.yaml"
FIXTURE="$ROOT/schemas/decision/fixtures/valid/allow.json"
: "\${PREFETCHGUARD_API_TOKEN:?Set a disposable PREFETCHGUARD_API_TOKEN for this smoke test}"

PROJECT="prefetchguard-smoke-\${GITHUB_RUN_ID:-local}-\${GITHUB_RUN_ATTEMPT:-1}-$$"
PORT="\${PREFETCHGUARD_SMOKE_PORT:-18080}"
BASE_URL="http://127.0.0.1:$PORT"
export COMPOSE_PROJECT_NAME="$PROJECT"
export PREFETCHGUARD_PORT="$PORT"

compose() {
  docker compose -p "$PROJECT" -f "$COMPOSE_FILE" "$@"
}

cleanup() {
  compose down --volumes --remove-orphans >/dev/null 2>&1 || true
}
trap cleanup EXIT

compose config --quiet
compose up -d --build

ready=0
for attempt in $(seq 1 60); do
  if curl --silent --fail "$BASE_URL/readyz" >/dev/null; then
    ready=1
    break
  fi
  sleep 2
done
if [[ "$ready" != 1 ]]; then
  compose ps
  compose logs --no-color collector
  echo "Collector did not become ready." >&2
  exit 1
fi

unauthorized_status="$(curl --silent --output /dev/null --write-out '%{http_code}' "$BASE_URL/v1/events?limit=1")"
if [[ "$unauthorized_status" != 401 ]]; then
  echo "Expected unauthenticated query to return 401; got $unauthorized_status." >&2
  exit 1
fi

payload="$(mktemp)"
response="$(mktemp)"
trap 'rm -f "$payload" "$response"; cleanup' EXIT
python3 - "$FIXTURE" "$payload" <<'PY'
import json
import sys
from pathlib import Path

record = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
payload = {
    "schemaVersion": "1.0.0",
    "events": [{"eventId": "compose-smoke-event", "decisionRecord": record}],
}
Path(sys.argv[2]).write_text(json.dumps(payload), encoding="utf-8")
PY

curl --silent --show-error --fail \
  -H "Authorization: Bearer $PREFETCHGUARD_API_TOKEN" \
  -H "Content-Type: application/json" \
  --data-binary "@$payload" \
  "$BASE_URL/v1/events:batch" >"$response"
python3 - "$response" <<'PY'
import json
import sys
from pathlib import Path

result = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
assert result["accepted"] == ["compose-smoke-event"], result
assert result["rejected"] == [], result
PY

compose down
compose up -d
ready=0
for attempt in $(seq 1 60); do
  if curl --silent --fail "$BASE_URL/readyz" >/dev/null; then
    ready=1
    break
  fi
  sleep 2
done
if [[ "$ready" != 1 ]]; then
  compose logs --no-color collector
  echo "Collector did not become ready after container recreation." >&2
  exit 1
fi

curl --silent --show-error --fail \
  -H "Authorization: Bearer $PREFETCHGUARD_API_TOKEN" \
  "$BASE_URL/v1/events?limit=10&offset=0" >"$response"
python3 - "$response" <<'PY'
import json
import sys
from pathlib import Path

result = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
ids = {item["eventId"] for item in result["items"]}
assert result["total"] == 1, result
assert ids == {"compose-smoke-event"}, result
PY

echo "PASS: Compose config, readiness, auth, ingestion, and SQLite persistence across container recreation."
