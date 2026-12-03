#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PROJECT="prefetchguard-dashboard-smoke-${RANDOM}-$$"
TOKEN="${PREFETCHGUARD_API_TOKEN:-dashboard-smoke-token-only}"
COMPOSE=(docker compose --project-name "$PROJECT" --profile dashboard --env-file "$ROOT/deploy/compose/.env.example" -f "$ROOT/deploy/compose/compose.yaml")

cleanup() {
  "${COMPOSE[@]}" down --volumes --remove-orphans >/dev/null 2>&1 || true
}
trap cleanup EXIT

export PREFETCHGUARD_API_TOKEN="$TOKEN"
export COMPOSE_PROJECT_NAME="$PROJECT"
export PREFETCHGUARD_PORT="$((18000 + RANDOM % 1000))"
export PREFETCHGUARD_DASHBOARD_PORT="$((19000 + RANDOM % 1000))"

"${COMPOSE[@]}" up -d --build
BASE="http://127.0.0.1:$PREFETCHGUARD_DASHBOARD_PORT"

ready=0
for attempt in $(seq 1 60); do
  if curl --silent --fail "$BASE/healthz" >/dev/null; then
    ready=1
    break
  fi
  sleep 2
done
if [[ "$ready" != 1 ]]; then
  "${COMPOSE[@]}" ps
  "${COMPOSE[@]}" logs --tail=100 dashboard collector
  exit 1
fi

curl --silent --show-error --fail "$BASE/" | grep -q "Decision operations"
curl --silent --show-error --fail "$BASE/styles.css" >/dev/null

unauthenticated="$(curl --silent --output /dev/null --write-out "%{http_code}" "$BASE/v1/events")"
[[ "$unauthenticated" == "401" ]]

authenticated="$(curl --silent --output /dev/null --write-out "%{http_code}" -H "Authorization: Bearer $TOKEN" "$BASE/v1/events")"
[[ "$authenticated" == "200" ]]

denied_method="$(curl --silent --output /dev/null --write-out "%{http_code}" -X POST "$BASE/v1/events")"
[[ "$denied_method" == "405" ]]

denied_path="$(curl --silent --output /dev/null --write-out "%{http_code}" "$BASE/v1/events:batch")"
[[ "$denied_path" == "404" ]]

"${COMPOSE[@]}" stop collector >/dev/null
upstream_failure="$(curl --silent --max-time 10 --output /dev/null --write-out "%{http_code}" -H "Authorization: Bearer $TOKEN" "$BASE/v1/events")"
[[ "$upstream_failure" == "502" ]]

echo "Dashboard container smoke test passed."
