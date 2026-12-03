#!/usr/bin/env bash
# Run three isolated PostgreSQL HA drills sequentially on one hosted runner.
set -u
set -o pipefail

compose=(docker compose -f deploy/collector/postgres-ha/compose.yaml)
overall_status=0
source_sha="${GITHUB_SHA:-unknown}"

if ! "${compose[@]}" config --format json | python scripts/collector/validate_postgres_compose.py; then
  echo "Refusing to start PostgreSQL HA fixture with non-loopback or unexpected port exposure." >&2
  exit 1
fi


for attempt in 1 2 3; do
  artifact_dir="artifacts/postgres-ha/attempt-${attempt}"
  mkdir -p "$artifact_dir"
  echo "Starting fresh PostgreSQL HA qualification attempt $attempt/3"

  "${compose[@]}" up -d --wait
  startup_status=$?
  if [ "$startup_status" -ne 0 ]; then
    overall_status=1
    {
      echo "PostgreSQL topology startup failed for attempt $attempt"
      "${compose[@]}" ps -a || true
      "${compose[@]}" logs --no-color || true
    } > "$artifact_dir/topology-startup.log" 2>&1
    cat "$artifact_dir/topology-startup.log"
    printf '{"schema_version":1,"kind":"synthetic_postgres_ha_drill","source_sha":"%s","qualification_attempt":%s,"result":"failed","failure_phase":"topology_startup"}\n' \
      "$source_sha" "$attempt" > "$artifact_dir/postgres-ha-drill.json"
  else
    PYTHONPATH=services/collector/src \
      GITHUB_SHA="$source_sha" \
      QUALIFICATION_ATTEMPT="$attempt" \
      PREFETCHGUARD_HA_ARTIFACT_DIR="$artifact_dir" \
      python scripts/collector/postgres_ha_drill.py
    drill_status=$?
    if [ "$drill_status" -ne 0 ]; then
      overall_status=1
      {
        echo "PostgreSQL HA drill failed for attempt $attempt"
        "${compose[@]}" ps -a || true
        "${compose[@]}" logs --no-color || true
      } > "$artifact_dir/topology-drill-failure.log" 2>&1
      cat "$artifact_dir/topology-drill-failure.log"
    fi
  fi

  "${compose[@]}" down -v
  teardown_status=$?
  if [ "$teardown_status" -ne 0 ]; then
    overall_status=1
  fi
done

exit "$overall_status"
